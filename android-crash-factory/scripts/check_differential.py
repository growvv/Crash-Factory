#!/usr/bin/env python3
"""
Device Farm Differential Check - Authoritative cloud verification.

Runs the final differential + stability gate on the cloud Device Farm
backend (buggy build must crash N/N runs, fixed build must not crash 0/N
runs). This is the expensive, quota-limited tier - only run this after
check_local_smoke.py has already passed, per the two-level verification
architecture (see orchestrator/async_orchestrator.py _run_phase_repro).

Usage (from a task working directory):
    python ../../scripts/check_differential.py
    python ../../scripts/check_differential.py --runs 3 -v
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


async def check_differential(task_dir: Path, task_id: str, verbose: bool = False) -> bool:
    config = load_config()
    executor = ScriptExecutor(config)

    build_manifest_path = task_dir / "build" / "build_manifest.json"
    repro_script_path = task_dir / "repro" / "repro_script.py"

    print(f"\n{Colors.BOLD}{'=' * 60}{Colors.ENDC}")
    print(f"{Colors.BOLD}Device Farm Differential Check: {task_id}{Colors.ENDC}")
    print(f"{Colors.BOLD}{'=' * 60}{Colors.ENDC}")

    backend = config.get('device_farm', {}).get('backend', 'stub')
    print(f"{Colors.DIM}Backend:{Colors.ENDC} {backend}")
    if backend == "stub":
        print(f"{Colors.YELLOW}⚠ No real Device Farm backend configured yet "
              f"(config.yaml device_farm.backend={backend!r}). Falling back to the mock backend - "
              f"results are synthetic, not a real cloud confirmation.{Colors.ENDC}\n")

    missing = [p.name for p in (build_manifest_path, repro_script_path) if not p.exists()]
    if missing:
        print(f"{Colors.RED}✗ Missing required files: {missing}{Colors.ENDC}")
        return False

    manifest = json.loads(build_manifest_path.read_text())
    buggy_apk = Path(manifest["buggy_apk_path"])
    fixed_apk = Path(manifest["fixed_apk_path"])

    print(f"{Colors.CYAN}Submitting differential verification job...{Colors.ENDC}")
    result = await executor.run_device_farm_differential(
        task_id=task_id, buggy_apk=buggy_apk, fixed_apk=fixed_apk,
        test_apk_path=repro_script_path,
    )

    print(f"\n{Colors.BOLD}Results:{Colors.ENDC}")
    print(f"  Buggy build : {result['buggy']['hit_count']}/{result['buggy']['total_runs']} matched "
          f"({'PASS' if result['buggy_pass'] else 'FAIL'})")
    print(f"  Fixed build : {result['fixed']['hit_count']}/{result['fixed']['total_runs']} matched "
          f"({'PASS' if result['fixed_pass'] else 'FAIL'})")

    if verbose:
        print(f"\n{Colors.DIM}Full result payload:{Colors.ENDC}")
        print(json.dumps(result, indent=2))

    result_path = task_dir / ".agent_state" / "repro_output" / "device_farm_result.json"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, indent=2))
    print(f"\n{Colors.DIM}Saved to {result_path.relative_to(task_dir)}{Colors.ENDC}")

    print(f"\n{Colors.BOLD}{'=' * 60}{Colors.ENDC}")
    if result['stable']:
        print(f"{Colors.GREEN}✓ DIFFERENTIAL CHECK PASSED{Colors.ENDC}")
    else:
        print(f"{Colors.RED}✗ DIFFERENTIAL CHECK FAILED{Colors.ENDC}")
        print(f"{Colors.DIM}Return to local iteration (check_local_smoke.py) before re-submitting.{Colors.ENDC}")
    print(f"{Colors.BOLD}{'=' * 60}{Colors.ENDC}\n")

    return result['stable']


async def main():
    parser = argparse.ArgumentParser(description="Device Farm differential check (for Repro agent)")
    parser.add_argument("task_id", nargs="?", help="Task ID (auto-detected if in task directory)")
    parser.add_argument("--dir", default="android_tasks", help="Tasks directory")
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

    success = await check_differential(task_dir, task_id, args.verbose)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())
