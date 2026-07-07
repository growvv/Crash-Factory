#!/usr/bin/env python3
"""
Repro Agent Self-Check - Local Emulator Smoke Test

Used by the Repro agent to iterate quickly: runs the current
repro/repro_script.py against the local emulator for both the buggy and
fixed builds and reports whether the target crash_signature.json matches
on buggy and does NOT match on fixed. This is the fast, cheap tier - it
does not touch the Device Farm quota.

Usage (from a task working directory):
    python ../../scripts/check_local_smoke.py
    python ../../scripts/check_local_smoke.py --runs 2 -v
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(PROJECT_ROOT))

import yaml
from orchestrator.script_executor import ScriptExecutor
from orchestrator.crash_signature_matcher import CrashSignature


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    CYAN = '\033[96m'
    DIM = '\033[2m'
    BOLD = '\033[1m'
    ENDC = '\033[0m'


def load_config() -> dict:
    config_path = PROJECT_ROOT / "config.yaml"
    if config_path.exists():
        with open(config_path) as f:
            return yaml.safe_load(f)
    return {}


async def check_local_smoke(task_dir: Path, task_id: str, runs: int, verbose: bool = False) -> bool:
    config = load_config()
    executor = ScriptExecutor(config)

    signature_path = task_dir / "repro" / "crash_signature.json"
    repro_script_path = task_dir / "repro" / "repro_script.py"
    build_manifest_path = task_dir / "build" / "build_manifest.json"

    print(f"\n{Colors.BOLD}{'=' * 60}{Colors.ENDC}")
    print(f"{Colors.BOLD}Repro Local Smoke Check: {task_id}{Colors.ENDC}")
    print(f"{Colors.BOLD}{'=' * 60}{Colors.ENDC}")

    missing = [p.name for p in (signature_path, repro_script_path, build_manifest_path) if not p.exists()]
    if missing:
        print(f"{Colors.RED}✗ Missing required files: {missing}{Colors.ENDC}")
        return False

    signature = CrashSignature.from_dict(json.loads(signature_path.read_text()))
    manifest = json.loads(build_manifest_path.read_text())
    buggy_apk = Path(manifest["buggy_apk_path"])
    fixed_apk = Path(manifest["fixed_apk_path"])
    package_name = signature.package

    print(f"{Colors.DIM}Target signature:{Colors.ENDC} {signature.crash_type} / {signature.package} "
          f"/ {signature.exception_type or signature.anr_reason_contains}")
    print(f"{Colors.DIM}Runs per variant:{Colors.ENDC} {runs}\n")

    print(f"{Colors.CYAN}Running local differential check...{Colors.ENDC}")
    result = await executor.run_local_differential_check(
        task_id=task_id, buggy_apk=buggy_apk, fixed_apk=fixed_apk,
        package_name=package_name, repro_script_path=repro_script_path,
        working_dir=task_dir, signature=signature, local_stability_runs=runs,
    )

    print(f"\n{Colors.BOLD}Results:{Colors.ENDC}")
    buggy_marks = ''.join('✓' if m else '✗' for m in result['buggy_runs'])
    fixed_marks = ''.join('✓' if m else '✗' for m in result['fixed_runs'])
    print(f"  Buggy build : {buggy_marks}  ({sum(result['buggy_runs'])}/{len(result['buggy_runs'])} matched, need {runs}/{runs})")
    print(f"  Fixed build : {fixed_marks}  ({sum(result['fixed_runs'])}/{len(result['fixed_runs'])} matched, need 0/{runs})")

    if verbose:
        print(f"\n{Colors.DIM}Buggy run details:{Colors.ENDC}")
        for i, detail in enumerate(result['buggy_details']):
            print(f"  [{i}] {detail}")
        print(f"\n{Colors.DIM}Fixed run details:{Colors.ENDC}")
        for i, detail in enumerate(result['fixed_details']):
            print(f"  [{i}] {detail}")

    print(f"\n{Colors.BOLD}{'=' * 60}{Colors.ENDC}")
    if result['passed']:
        print(f"{Colors.GREEN}✓ LOCAL SMOKE CHECK PASSED{Colors.ENDC}")
        print(f"{Colors.DIM}Stable enough to escalate to Device Farm.{Colors.ENDC}")
    else:
        print(f"{Colors.RED}✗ LOCAL SMOKE CHECK FAILED{Colors.ENDC}")
        print(f"{Colors.DIM}Adjust repro_script.py (path/locator/timing/detection/precondition) and retry.{Colors.ENDC}")
    print(f"{Colors.BOLD}{'=' * 60}{Colors.ENDC}\n")

    return result['passed']


async def main():
    parser = argparse.ArgumentParser(description="Local emulator smoke check (for Repro agent)")
    parser.add_argument("task_id", nargs="?", help="Task ID (auto-detected if in task directory)")
    parser.add_argument("--dir", default="android_tasks", help="Tasks directory")
    parser.add_argument("--runs", type=int, default=2, help="Runs per variant (default: 2)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    args = parser.parse_args()

    log_level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(level=log_level, format='%(asctime)s [%(name)s] %(message)s', datefmt='%H:%M:%S')

    if args.task_id:
        task_dir = PROJECT_ROOT / args.dir / args.task_id
        task_id = args.task_id
    else:
        task_dir = Path.cwd()
        task_id = task_dir.name

    if not task_dir.exists():
        print(f"{Colors.RED}Error: task directory not found: {task_dir}{Colors.ENDC}")
        sys.exit(1)

    success = await check_local_smoke(task_dir, task_id, args.runs, args.verbose)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())
