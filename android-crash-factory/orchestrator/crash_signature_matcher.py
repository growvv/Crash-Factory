"""
Crash Signature Matcher

Parses Android logcat/ANR output and decides whether it matches a task's
target crash signature. This is the oracle primitive used by both the local
emulator loop and the Device Farm differential gate:

    buggy build  -> must match target signature N/N runs
    fixed build  -> must NOT match (0/N runs) + functional smoke test passes

Scope for v1 (see project plan): Java/Kotlin uncaught exceptions
("FATAL EXCEPTION") and ANRs ("am_anr" / Application Not Responding dialogs).
Native crashes (tombstones) are a stretch goal and are intentionally not
handled here yet - `match_native_crash` is a documented no-op stub.

A signature is a small JSON-serializable dict (see `CrashSignature`) produced
by the Generator agent from the mined issue/fix pair. Matching is intentionally
permissive on stack depth (real-world stack traces drift slightly across
Android versions/ROMs) but strict on exception type + throwing method, which
is what actually identifies "this is the same bug".
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


# Matches lines like:
#   FATAL EXCEPTION: main
#   Process: com.example.app, PID: 1234
#   java.lang.NullPointerException: Attempt to invoke virtual method ...
#       at com.example.app.MainActivity.onCreate(MainActivity.java:42)
FATAL_EXCEPTION_HEADER_RE = re.compile(r'FATAL EXCEPTION:\s*(?P<thread>\S+)')
PROCESS_LINE_RE = re.compile(r'Process:\s*(?P<package>[\w.]+),\s*PID:\s*(?P<pid>\d+)')
EXCEPTION_TYPE_RE = re.compile(
    r'^(?P<exc_type>[\w.$]+(?:Exception|Error))(?::\s*(?P<message>.*))?$'
)
STACK_FRAME_RE = re.compile(
    r'^\s*at\s+(?P<frame>[\w.$]+\.[\w$<>]+)\(([\w.]+):?(\d+)?\)'
)

# ANR block header emitted by `am_anr` / dropbox entries, e.g.:
#   ANR in com.example.app (com.example.app/.MainActivity)
#   Reason: Input dispatching timed out
ANR_HEADER_RE = re.compile(r'ANR in\s+(?P<package>[\w.]+)')
ANR_REASON_RE = re.compile(r'Reason:\s*(?P<reason>.+)')


@dataclass
class CrashSignature:
    """
    Target crash signature produced by the Generator agent.

    `crash_type` is one of: 'exception', 'anr'.
    `exception_type` (exception only): fully-qualified exception class, e.g.
        'java.lang.NullPointerException'
    `throwing_method` (exception only): fully-qualified method where the top
        (or near-top) frame of the app's own code appears, e.g.
        'com.example.app.MainActivity.onCreate'. Matching allows the target
        frame to appear within the top `frame_window` frames, not just frame 0,
        since intermediate framework frames vary across OS versions.
    `anr_reason_contains` (anr only): substring expected in the ANR Reason line.
    `package` : app package name, used to disambiguate multi-process logcat.
    `frame_window`: how many stack frames from the top to search for
        `throwing_method` (default 5).
    """
    crash_type: str
    package: str
    exception_type: Optional[str] = None
    throwing_method: Optional[str] = None
    anr_reason_contains: Optional[str] = None
    frame_window: int = 5

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CrashSignature':
        return cls(
            crash_type=data['crash_type'],
            package=data['package'],
            exception_type=data.get('exception_type'),
            throwing_method=data.get('throwing_method'),
            anr_reason_contains=data.get('anr_reason_contains'),
            frame_window=data.get('frame_window', 5),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            'crash_type': self.crash_type,
            'package': self.package,
            'exception_type': self.exception_type,
            'throwing_method': self.throwing_method,
            'anr_reason_contains': self.anr_reason_contains,
            'frame_window': self.frame_window,
        }


@dataclass
class MatchResult:
    """Result of attempting to match logcat output against a signature."""
    matched: bool
    crash_type_found: Optional[str] = None  # 'exception', 'anr', or None
    detail: str = ""
    matched_frame: Optional[str] = None


def _extract_exception_blocks(logcat_text: str) -> List[Dict[str, Any]]:
    """
    Extract all FATAL EXCEPTION blocks from raw logcat text.

    Returns a list of dicts: {package, exc_type, message, frames: [str, ...]}
    """
    blocks = []
    lines = logcat_text.splitlines()
    i = 0
    while i < len(lines):
        header_match = FATAL_EXCEPTION_HEADER_RE.search(lines[i])
        if not header_match:
            i += 1
            continue

        # Scan forward for Process: line and the exception type line, then frames.
        package = None
        exc_type = None
        message = None
        frames: List[str] = []

        j = i + 1
        # Look ahead a bounded window for Process:/exception-type line, then frames
        # until a blank line, a new header, or end of buffer.
        while j < len(lines) and j < i + 400:
            line = lines[j]

            proc_match = PROCESS_LINE_RE.search(line)
            if proc_match and package is None:
                package = proc_match.group('package')

            if exc_type is None:
                exc_match = EXCEPTION_TYPE_RE.match(line.strip())
                if exc_match and ('.' in exc_match.group('exc_type')):
                    exc_type = exc_match.group('exc_type')
                    message = exc_match.group('message')

            frame_match = STACK_FRAME_RE.match(line)
            if frame_match:
                frames.append(frame_match.group('frame'))
            elif exc_type is not None and frames and not line.strip().startswith('Caused by') \
                    and not frame_match and line.strip() == "":
                # blank line after we've started collecting frames -> block ends
                break

            if FATAL_EXCEPTION_HEADER_RE.search(line) and j != i:
                # next crash block starts
                break

            j += 1

        blocks.append({
            'package': package,
            'exc_type': exc_type,
            'message': message,
            'frames': frames,
        })
        i = j if j > i else i + 1

    return blocks


def _extract_anr_blocks(logcat_text: str) -> List[Dict[str, Any]]:
    """Extract ANR blocks (package, reason) from raw logcat/dropbox text."""
    blocks = []
    lines = logcat_text.splitlines()
    for idx, line in enumerate(lines):
        header_match = ANR_HEADER_RE.search(line)
        if not header_match:
            continue

        package = header_match.group('package')
        reason = None
        for lookahead in lines[idx:idx + 20]:
            reason_match = ANR_REASON_RE.search(lookahead)
            if reason_match:
                reason = reason_match.group('reason').strip()
                break

        blocks.append({'package': package, 'reason': reason})

    return blocks


def match_exception_crash(logcat_text: str, signature: CrashSignature) -> MatchResult:
    """Check whether logcat_text contains a FATAL EXCEPTION matching signature."""
    blocks = _extract_exception_blocks(logcat_text)
    if not blocks:
        return MatchResult(matched=False, detail="No FATAL EXCEPTION block found in logcat")

    for block in blocks:
        if block['package'] != signature.package:
            continue

        if signature.exception_type and block['exc_type'] != signature.exception_type:
            continue

        if signature.throwing_method:
            window = block['frames'][:signature.frame_window]
            hit = next((f for f in window if f == signature.throwing_method), None)
            if hit is None:
                continue
            return MatchResult(
                matched=True,
                crash_type_found='exception',
                detail=f"Matched {block['exc_type']} at {hit}",
                matched_frame=hit,
            )
        else:
            # No throwing_method constraint - exception type + package match is enough.
            return MatchResult(
                matched=True,
                crash_type_found='exception',
                detail=f"Matched {block['exc_type']} (no throwing_method constraint)",
            )

    return MatchResult(
        matched=False,
        crash_type_found='exception' if blocks else None,
        detail=f"Found {len(blocks)} exception block(s) but none matched "
               f"package={signature.package} exception_type={signature.exception_type} "
               f"throwing_method={signature.throwing_method}",
    )


def match_anr(logcat_text: str, signature: CrashSignature) -> MatchResult:
    """Check whether logcat_text contains an ANR matching signature."""
    blocks = _extract_anr_blocks(logcat_text)
    if not blocks:
        return MatchResult(matched=False, detail="No ANR block found in logcat")

    for block in blocks:
        if block['package'] != signature.package:
            continue

        if signature.anr_reason_contains:
            if not block['reason'] or signature.anr_reason_contains.lower() not in block['reason'].lower():
                continue

        return MatchResult(
            matched=True,
            crash_type_found='anr',
            detail=f"Matched ANR in {block['package']}: {block['reason']}",
        )

    return MatchResult(
        matched=False,
        crash_type_found='anr' if blocks else None,
        detail=f"Found {len(blocks)} ANR block(s) but none matched "
               f"package={signature.package} reason_contains={signature.anr_reason_contains}",
    )


def match_native_crash(logcat_text: str, tombstone_text: str, signature: CrashSignature) -> MatchResult:
    """
    Stub for native (SIGSEGV/SIGABRT) crash matching via symbolized tombstones.

    Not implemented in v1 - native crash reproduction requires NDK symbol
    resolution and is scoped out per the project plan (Java/Kotlin exceptions
    and ANRs only for the first benchmark batch). Calling this raises
    NotImplementedError so a Repro agent cannot silently produce a false
    "matched" result for a crash_type it doesn't actually support.
    """
    raise NotImplementedError(
        "Native crash matching (tombstone symbolication) is out of scope for v1. "
        "Signatures with crash_type='native' should be rejected by the Generator "
        "or Curator agent before reaching Repro."
    )


def match_crash_signature(logcat_text: str, signature: CrashSignature) -> MatchResult:
    """
    Dispatch to the appropriate matcher based on signature.crash_type.

    This is the single entry point Repro/verification scripts should call.
    """
    if signature.crash_type == 'exception':
        return match_exception_crash(logcat_text, signature)
    elif signature.crash_type == 'anr':
        return match_anr(logcat_text, signature)
    elif signature.crash_type == 'native':
        raise NotImplementedError(
            "crash_type='native' is out of scope for v1 (see match_native_crash)."
        )
    else:
        raise ValueError(f"Unknown crash_type: {signature.crash_type}")


def evaluate_differential_runs(
    buggy_logcats: List[str],
    fixed_logcats: List[str],
    signature: CrashSignature,
) -> Dict[str, Any]:
    """
    Evaluate the stability-gate oracle: signature must match on ALL buggy runs
    and on NONE of the fixed runs.

    Args:
        buggy_logcats: list of raw logcat text, one per repro run on the buggy build
        fixed_logcats: list of raw logcat text, one per repro run on the fixed build
        signature: target crash signature

    Returns:
        dict with per-run match booleans and an overall `passed` verdict.
    """
    buggy_results = [match_crash_signature(text, signature) for text in buggy_logcats]
    fixed_results = [match_crash_signature(text, signature) for text in fixed_logcats]

    buggy_all_matched = all(r.matched for r in buggy_results) and len(buggy_results) > 0
    fixed_none_matched = all(not r.matched for r in fixed_results) and len(fixed_results) > 0

    return {
        'passed': buggy_all_matched and fixed_none_matched,
        'buggy_runs': [r.matched for r in buggy_results],
        'fixed_runs': [r.matched for r in fixed_results],
        'buggy_all_matched': buggy_all_matched,
        'fixed_none_matched': fixed_none_matched,
        'buggy_details': [r.detail for r in buggy_results],
        'fixed_details': [r.detail for r in fixed_results],
    }
