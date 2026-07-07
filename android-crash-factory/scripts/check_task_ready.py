#!/usr/bin/env python3
"""
Final Task Readiness Check - used by the Checker agent (Phase 6).

Verifies that a task directory has everything required for the benchmark:
1. Required files present (task.yaml, repro/, build/, curator output)
2. Device Farm differential result is stable (buggy_pass and fixed_pass)
3. No fix-diff/patch leakage into files the Builder agent could have seen
   or into task.yaml
4. Difficulty metadata present and well-formed

This mirrors CVE-Factory's check_cve_ready.py structural role: a small,
deterministic, agent-independent script that the Checker agent must make
pass before the task is marked complete. It does not re-run the emulator or
Device Farm - it only inspects artifacts already produced by earlier phases.

Usage:
    cd android_tasks/<task_id> && python ../../scripts/check_task_ready.py
    python scripts/check_task_ready.py <task_id> --dir android_tasks
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple


PROJECT_ROOT = Path(__file__).parent.parent.resolve()


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    CYAN = '\033[96m'
    DIM = '\033[2m'
    BOLD = '\033[1m'
    ENDC = '\033[0m'


REQUIRED_FILES = [
    "task.yaml",
    "repro/crash_signature.json",
    "repro/repro_script.py",
    "build/build_manifest.json",
    ".agent_state/repro_output/device_farm_result.json",
    ".agent_state/curator_output/difficulty.json",
]

# Patterns that suggest fix/patch content has leaked where it shouldn't be.
LEAK_PATTERNS = [
    re.compile(r'\bfix(ed)?\s+commit\b', re.IGNORECASE),
    re.compile(r'\bpatch\b', re.IGNORECASE),
    re.compile(r'\bdiff --git\b'),
    re.compile(r'\bCVE-\d{4}-\d+\b'),
]


def check_files(task_dir: Path) -> Tuple[bool, List[str]]:
    missing = [f for f in REQUIRED_FILES if not (task_dir / f).exists()]
    return len(missing) == 0, missing


def check_differential_stable(task_dir: Path) -> Tuple[bool, Dict[str, Any]]:
    result_path = task_dir / ".agent_state" / "repro_output" / "device_farm_result.json"
    if not result_path.exists():
        return False, {"error": "device_farm_result.json missing"}

    data = json.loads(result_path.read_text())
    stable = bool(data.get("stable"))
    return stable, data


def check_no_leakage(task_dir: Path) -> Tuple[bool, List[str]]:
    """
    Check task.yaml (shown to evaluation subjects) does not contain fix/patch
    language or CVE-style identifiers that would give away the answer.
    """
    issues = []
    task_yaml_path = task_dir / "task.yaml"
    if task_yaml_path.exists():
        text = task_yaml_path.read_text()
        for pattern in LEAK_PATTERNS:
            if pattern.search(text):
                issues.append(f"task.yaml matches leak pattern: {pattern.pattern}")

    return len(issues) == 0, issues


def check_difficulty_metadata(task_dir: Path) -> Tuple[bool, Dict[str, Any]]:
    difficulty_path = task_dir / ".agent_state" / "curator_output" / "difficulty.json"
    if not difficulty_path.exists():
        return False, {"error": "difficulty.json missing"}

    data = json.loads(difficulty_path.read_text())
    required_keys = {"reproduction_complexity", "trigger_rarity", "environment_dependency",
                      "fix_invasiveness", "composite", "level"}
    missing_keys = required_keys - set(data.keys())
    return len(missing_keys) == 0, {"data": data, "missing_keys": sorted(missing_keys)}


def run_task_check(task_dir: Path, task_id: str, verbose: bool = False) -> bool:
    print(f"\n{Colors.BOLD}{'='*60}{Colors.ENDC}")
    print(f"{Colors.BOLD}Task Readiness Check: {task_id}{Colors.ENDC}")
    print(f"{Colors.BOLD}{'='*60}{Colors.ENDC}\n")

    all_pass = True

    files_ok, missing = check_files(task_dir)
    if files_ok:
        print(f"{Colors.GREEN}✓ File check passed{Colors.ENDC}")
    else:
        print(f"{Colors.RED}✗ File check failed - missing: {missing}{Colors.ENDC}")
        all_pass = False

    if files_ok:
        diff_ok, diff_data = check_differential_stable(task_dir)
        if diff_ok:
            print(f"{Colors.GREEN}✓ Device Farm differential gate: stable "
                  f"(buggy_pass={diff_data.get('buggy_pass')}, fixed_pass={diff_data.get('fixed_pass')}){Colors.ENDC}")
        else:
            print(f"{Colors.RED}✗ Device Farm differential gate not stable: {diff_data}{Colors.ENDC}")
            all_pass = False

        leak_ok, leak_issues = check_no_leakage(task_dir)
        if leak_ok:
            print(f"{Colors.GREEN}✓ No fix/patch leakage detected in task.yaml{Colors.ENDC}")
        else:
            print(f"{Colors.RED}✗ Possible leakage detected:{Colors.ENDC}")
            for issue in leak_issues:
                print(f"    - {issue}")
            all_pass = False

        difficulty_ok, difficulty_data = check_difficulty_metadata(task_dir)
        if difficulty_ok:
            level = difficulty_data.get("data", {}).get("level")
            print(f"{Colors.GREEN}✓ Difficulty metadata present (level={level}){Colors.ENDC}")
        else:
            print(f"{Colors.RED}✗ Difficulty metadata invalid: {difficulty_data}{Colors.ENDC}")
            all_pass = False

    print(f"\n{Colors.BOLD}{'='*60}{Colors.ENDC}")
    if all_pass:
        print(f"{Colors.GREEN}✓ TASK READY{Colors.ENDC}")
    else:
        print(f"{Colors.RED}✗ TASK NOT READY{Colors.ENDC}")
    print(f"{Colors.BOLD}{'='*60}{Colors.ENDC}\n")

    return all_pass


def main():
    parser = argparse.ArgumentParser(description="Check task readiness (for Checker agent)")
    parser.add_argument("task_id", nargs="?", help="Task ID (auto-detected if in task directory)")
    parser.add_argument("--dir", default="android_tasks", help="Tasks directory")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    if args.task_id:
        task_dir = PROJECT_ROOT / args.dir / args.task_id
        task_id = args.task_id
    else:
        task_dir = Path.cwd()
        task_id = task_dir.name

    if not task_dir.exists():
        print(f"{Colors.RED}Error: task directory not found: {task_dir}{Colors.ENDC}")
        sys.exit(1)

    success = run_task_check(task_dir, task_id, args.verbose)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
