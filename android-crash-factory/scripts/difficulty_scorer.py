#!/usr/bin/env python3
"""
Difficulty Scorer - Automatic multi-dimensional difficulty assessment.

Ported from the AutoCrash design (see materials/drift_paper.md): difficulty
is decomposed into orthogonal, automatically-computed dimensions rather than
a single LLM-assigned score, so curation can reason about *why* something
is hard, not just a black-box number, and so it doesn't require manual
annotation to scale.

Dimensions (v1, scoped to the Java/Kotlin exception + ANR crash types this
pipeline supports):

1. reproduction_complexity - how many distinct UI actions/preconditions the
   repro script needs (derived from repro_script.py's action count + whether
   it needs a seeded/mocked backend state).
2. trigger_rarity - how deep/unusual the code path is (derived from stack
   frame count to reach the throwing method, and whether the throwing method
   is reached via a callback/async path vs. direct UI callback).
3. environment_dependency - how much the crash depends on environment
   conditions (network state, locale, specific API level range) rather than
   pure UI interaction.
4. fix_invasiveness - size/scope of the fix diff (lines changed, files
   touched) as a proxy for how deep the underlying bug is.

This module is intentionally a *scorer*, not a *judge*: it produces raw
per-dimension numbers plus a weighted composite, and the Curator agent
decides what to do with them (accept, request rework, or reject to keep
the benchmark's difficulty distribution balanced).
"""

import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional


# Default weights - can be overridden by config.yaml curator.difficulty_weights.
DEFAULT_WEIGHTS = {
    "reproduction_complexity": 0.35,
    "trigger_rarity": 0.30,
    "environment_dependency": 0.20,
    "fix_invasiveness": 0.15,
}


@dataclass
class DifficultyScore:
    reproduction_complexity: float  # 0-5
    trigger_rarity: float           # 0-5
    environment_dependency: float   # 0-5
    fix_invasiveness: float         # 0-5
    composite: float                # weighted 0-5
    level: int                      # 1-5 bucketed difficulty level
    detail: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


ASYNC_MARKERS = re.compile(r'\b(runOnUiThread|postDelayed|Handler|Executors|CompletableFuture|Coroutine|launch\s*\{|withContext)\b')
NETWORK_MARKERS = re.compile(r'\b(Retrofit|OkHttp|HttpURLConnection|Volley|Socket|NetworkInfo)\b')
LOCALE_MARKERS = re.compile(r'\b(Locale|getResources\(\)\.getConfiguration|LocaleList)\b')
API_LEVEL_MARKERS = re.compile(r'\bBuild\.VERSION\.SDK_INT\b')


def _score_reproduction_complexity(repro_script_text: str, requires_seeded_state: bool) -> float:
    """
    Count distinct simulated UI actions (click/type/scroll/wait-for calls) in
    the repro script as a proxy for how many steps a human/agent needs to get
    to the crash. More steps + needing seeded backend state => harder.
    """
    action_calls = re.findall(
        r'\.(click|tap|type_text|scroll|swipe|long_click|wait_for|press_back|rotate)\s*\(',
        repro_script_text,
    )
    step_count = len(action_calls)

    # Piecewise mapping: 1-2 steps trivial, 10+ steps very complex.
    if step_count <= 2:
        base = 1.0
    elif step_count <= 4:
        base = 2.0
    elif step_count <= 7:
        base = 3.0
    elif step_count <= 10:
        base = 4.0
    else:
        base = 5.0

    if requires_seeded_state:
        base = min(5.0, base + 1.0)

    return base


def _score_trigger_rarity(stack_frames: List[str], throwing_method: Optional[str]) -> float:
    """
    Deeper call chains to reach the throwing method, and async/callback
    hops along the way, indicate a more obscure trigger condition.
    """
    if not stack_frames:
        return 2.5  # unknown - assume moderate

    depth = len(stack_frames)
    combined = " ".join(stack_frames)
    async_hops = len(ASYNC_MARKERS.findall(combined))

    if depth <= 3:
        base = 1.0
    elif depth <= 6:
        base = 2.0
    elif depth <= 10:
        base = 3.0
    else:
        base = 4.0

    base = min(5.0, base + 0.5 * async_hops)
    return base


def _score_environment_dependency(source_snippet: str) -> float:
    """
    Higher score when the crashing code path is gated on network state,
    locale, or a specific SDK_INT range - these are harder to guarantee
    deterministically across the local emulator and Device Farm's fleet.
    """
    score = 0.0
    if NETWORK_MARKERS.search(source_snippet):
        score += 2.0
    if LOCALE_MARKERS.search(source_snippet):
        score += 1.5
    if API_LEVEL_MARKERS.search(source_snippet):
        score += 1.5
    return min(5.0, score) if score > 0 else 1.0


def _score_fix_invasiveness(fix_diff_stats: Dict[str, int]) -> float:
    """
    fix_diff_stats: {'files_changed': int, 'lines_added': int, 'lines_removed': int}
    Larger, more spread-out fixes suggest a deeper structural bug.
    """
    files = fix_diff_stats.get("files_changed", 1)
    lines = fix_diff_stats.get("lines_added", 0) + fix_diff_stats.get("lines_removed", 0)

    if files <= 1 and lines <= 5:
        return 1.0
    elif files <= 1 and lines <= 20:
        return 2.0
    elif files <= 2 and lines <= 50:
        return 3.0
    elif files <= 4 and lines <= 120:
        return 4.0
    else:
        return 5.0


def _bucket_level(composite: float) -> int:
    """Map a 0-5 composite score into a 1-5 difficulty level bucket."""
    if composite < 1.5:
        return 1
    elif composite < 2.5:
        return 2
    elif composite < 3.5:
        return 3
    elif composite < 4.5:
        return 4
    else:
        return 5


def score_task(
    repro_script_text: str,
    requires_seeded_state: bool,
    stack_frames: List[str],
    throwing_method: Optional[str],
    source_snippet: str,
    fix_diff_stats: Dict[str, int],
    weights: Optional[Dict[str, float]] = None,
) -> DifficultyScore:
    weights = weights or DEFAULT_WEIGHTS

    repro_complexity = _score_reproduction_complexity(repro_script_text, requires_seeded_state)
    trigger_rarity = _score_trigger_rarity(stack_frames, throwing_method)
    env_dependency = _score_environment_dependency(source_snippet)
    fix_invasiveness = _score_fix_invasiveness(fix_diff_stats)

    composite = (
        repro_complexity * weights["reproduction_complexity"]
        + trigger_rarity * weights["trigger_rarity"]
        + env_dependency * weights["environment_dependency"]
        + fix_invasiveness * weights["fix_invasiveness"]
    )

    return DifficultyScore(
        reproduction_complexity=repro_complexity,
        trigger_rarity=trigger_rarity,
        environment_dependency=env_dependency,
        fix_invasiveness=fix_invasiveness,
        composite=round(composite, 2),
        level=_bucket_level(composite),
        detail={
            "weights_used": weights,
            "stack_depth": len(stack_frames),
            "repro_action_count": len(re.findall(
                r'\.(click|tap|type_text|scroll|swipe|long_click|wait_for|press_back|rotate)\s*\(',
                repro_script_text,
            )),
        },
    )


def score_task_from_dir(task_dir: Path, weights: Optional[Dict[str, float]] = None) -> DifficultyScore:
    """Convenience entry point for the Curator agent / curator.md workflow."""
    repro_script_path = task_dir / "repro" / "repro_script.py"
    signature_path = task_dir / "repro" / "crash_signature.json"
    fix_stats_path = task_dir / ".agent_state" / "generator_output" / "fix_diff_stats.json"

    repro_script_text = repro_script_path.read_text() if repro_script_path.exists() else ""
    signature = json.loads(signature_path.read_text()) if signature_path.exists() else {}
    fix_stats = json.loads(fix_stats_path.read_text()) if fix_stats_path.exists() else {}

    return score_task(
        repro_script_text=repro_script_text,
        requires_seeded_state=signature.get("requires_seeded_state", False),
        stack_frames=signature.get("stack_frames", []),
        throwing_method=signature.get("throwing_method"),
        source_snippet=signature.get("source_snippet", ""),
        fix_diff_stats=fix_stats,
        weights=weights,
    )


if __name__ == "__main__":
    import sys
    task_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    result = score_task_from_dir(task_dir)
    print(json.dumps(result.to_dict(), indent=2))
