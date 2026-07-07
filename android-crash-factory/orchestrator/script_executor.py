"""
Script Executor - Automatic Script Execution for the Android Crash Factory

Executes the heavy, deterministic operations that the orchestrator drives
directly (not left to agent judgment): Gradle builds, local-emulator repro
attempts, and cloud Device Farm differential jobs. Ported from CVE-Factory's
script_executor.py; Docker-container test execution is replaced with
Gradle build + adb/emulator + Device Farm calls.
"""

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Dict, Any, Optional, List

from .local_emulator_client import LocalEmulatorClient
from .device_farm_client import DeviceFarmClient, load_device_farm_client_from_config
from .crash_signature_matcher import CrashSignature, match_crash_signature, evaluate_differential_runs


class ScriptExecutor:
    """
    Executes automatic scripts for Gradle builds, local emulator attempts,
    and Device Farm jobs. These are part of the orchestrator, not agent tools -
    though thin CLI wrappers under scripts/ expose the same logic to agents
    for self-checking (see check_local_smoke.py).
    """

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.base_dir = Path(__file__).parent.parent

        docker_config = config.get('docker', {})
        self.max_memory = docker_config.get('max_memory_per_container', '8G')
        self.max_cpu = docker_config.get('max_cpu_per_container', 4)

        # One LocalEmulatorClient per task_id, created lazily and reused across
        # the repro phase's iteration loop so the AVD stays warm between attempts.
        self._emulator_clients: Dict[str, LocalEmulatorClient] = {}

        # Single shared Device Farm client (backend chosen in config.yaml).
        self._device_farm_client: Optional[DeviceFarmClient] = None

    # =========================================================================
    # Generic subprocess helper
    # =========================================================================

    async def _run_command(
        self, cmd: List[str], cwd: Path, timeout: Optional[int] = None, task_id: str = "unknown",
        env: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        self.logger.debug(f"[{task_id}] Running command: {' '.join(cmd)}")

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(cwd),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, **(env or {})},
            )
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
            return {
                'success': process.returncode == 0,
                'stdout': stdout.decode(errors='replace'),
                'stderr': stderr.decode(errors='replace'),
                'returncode': process.returncode,
            }
        except asyncio.TimeoutError:
            self.logger.warning(f"[{task_id}] Command timed out after {timeout}s: {' '.join(cmd)}")
            return {'success': False, 'stdout': '', 'stderr': f'Timeout after {timeout}s', 'returncode': -1}
        except Exception as e:
            self.logger.error(f"[{task_id}] Command failed: {e}")
            return {'success': False, 'stdout': '', 'stderr': str(e), 'returncode': -1}

    # =========================================================================
    # Builder phase: dual-version Gradle build
    # =========================================================================

    async def build_variant(
        self, working_dir: Path, task_id: str, variant: str, repo_dir: str = "repo",
        gradle_task: str = "assembleDebug", timeout: int = 1800,
    ) -> Dict[str, Any]:
        """
        Build one variant ('buggy' or 'fixed') via Gradle inside the checked-out
        repo (Builder agent is expected to have already `git checkout`'d the
        correct commit into working_dir/<repo_dir>_<variant>/ before calling this,
        or this runs Gradle against whatever HEAD currently is).

        Returns success + the path where the built APK should be, so the caller
        (Builder agent, or a self-check script) can verify it was produced.
        """
        repo_path = working_dir / f"{repo_dir}_{variant}"
        if not repo_path.exists():
            return {'success': False, 'error': f"Repo checkout not found: {repo_path}"}

        gradlew = repo_path / "gradlew"
        cmd = [str(gradlew) if gradlew.exists() else "gradle", gradle_task, "--console=plain"]

        result = await self._run_command(cmd, cwd=repo_path, timeout=timeout, task_id=task_id)
        result['variant'] = variant
        result['repo_path'] = str(repo_path)
        return result

    async def locate_built_apk(self, repo_path: Path, variant: str) -> Optional[Path]:
        """Search common Gradle output locations for the assembled debug APK."""
        candidates = list(repo_path.glob("**/build/outputs/apk/**/*.apk"))
        # Prefer debug variants that aren't androidTest/unaligned artifacts.
        preferred = [c for c in candidates if 'debug' in c.name.lower() and 'androidTest' not in str(c)]
        chosen = preferred[0] if preferred else (candidates[0] if candidates else None)
        return chosen

    # =========================================================================
    # Repro phase: local emulator fast-iteration layer
    # =========================================================================

    def _get_emulator_client(self, task_id: str) -> LocalEmulatorClient:
        if task_id not in self._emulator_clients:
            self._emulator_clients[task_id] = LocalEmulatorClient(self.config, task_id=task_id)
        return self._emulator_clients[task_id]

    async def run_local_repro_attempt(
        self, task_id: str, apk_path: Path, package_name: str,
        repro_script_path: Path, working_dir: Path,
    ) -> Dict[str, Any]:
        """
        One local-emulator attempt against a single build variant. Ensures the
        AVD exists and is booted (idempotent after the first call for this
        task_id), then runs install -> script -> logcat dump -> uninstall.
        """
        client = self._get_emulator_client(task_id)

        if not client.handle.booted:
            await client.ensure_avd()
            await client.start()
            booted = await client.wait_for_boot()
            if not booted:
                return {'success': False, 'error': 'Emulator failed to boot within timeout'}
            await client.save_clean_snapshot()

        attempt = await client.run_attempt(
            apk_path=apk_path, package_name=package_name,
            repro_script_path=repro_script_path, working_dir=working_dir,
        )
        return {'success': attempt['install_result']['success'], **attempt}

    async def run_local_differential_check(
        self, task_id: str, buggy_apk: Path, fixed_apk: Path, package_name: str,
        repro_script_path: Path, working_dir: Path, signature: CrashSignature,
        local_stability_runs: int = 2,
    ) -> Dict[str, Any]:
        """
        Fast local pre-check before spending Device Farm budget: run the repro
        script `local_stability_runs` times against buggy and against fixed,
        and evaluate the same differential oracle used by the cloud gate.

        This is NOT the authoritative gate (real devices can diverge from the
        emulator) - it's a cheap filter so we only escalate scripts that
        already look stable.
        """
        buggy_logcats = []
        for _ in range(local_stability_runs):
            attempt = await self.run_local_repro_attempt(task_id, buggy_apk, package_name, repro_script_path, working_dir)
            buggy_logcats.append(attempt.get('logcat', ''))

        fixed_logcats = []
        for _ in range(local_stability_runs):
            attempt = await self.run_local_repro_attempt(task_id, fixed_apk, package_name, repro_script_path, working_dir)
            fixed_logcats.append(attempt.get('logcat', ''))

        evaluation = evaluate_differential_runs(buggy_logcats, fixed_logcats, signature)
        evaluation['tier'] = 'local_emulator'
        return evaluation

    async def cleanup_task_emulator(self, task_id: str) -> None:
        """Stop and release the emulator instance for a task, if one was started."""
        client = self._emulator_clients.pop(task_id, None)
        if client is not None:
            await client.stop()

    # =========================================================================
    # Repro phase: cloud Device Farm authoritative gate
    # =========================================================================

    def _get_device_farm_client(self) -> DeviceFarmClient:
        if self._device_farm_client is None:
            self._device_farm_client = load_device_farm_client_from_config(self.config)
        return self._device_farm_client

    async def run_device_farm_differential(
        self, task_id: str, buggy_apk: Path, fixed_apk: Path, test_apk_path: Path,
    ) -> Dict[str, Any]:
        """
        Run the authoritative cloud differential + stability gate. This is the
        expensive, quota-limited call - only invoked by the orchestrator after
        run_local_differential_check has already passed, per the two-level
        verification architecture.
        """
        df_config = self.config.get('device_farm', {})
        runs = df_config.get('stability_runs', 3)
        timeout = df_config.get('job_timeout_seconds', 1800)

        client = self._get_device_farm_client()
        loop = asyncio.get_event_loop()
        # DeviceFarmClient's methods are currently synchronous (blocking poll loop);
        # run in executor so the orchestrator's event loop isn't blocked.
        result = await loop.run_in_executor(
            None,
            lambda: client.run_differential_verification(
                task_id=task_id, buggy_apk=buggy_apk, fixed_apk=fixed_apk,
                test_apk_path=test_apk_path, runs=runs, max_wait_seconds=timeout,
            ),
        )
        result['tier'] = 'device_farm'
        return result

    # =========================================================================
    # Cleanup
    # =========================================================================

    async def cleanup_task(self, working_dir: Path, task_id: str) -> Dict[str, Any]:
        """Release local resources (emulator) held for this task. Build artifacts
        (APKs) are intentionally left on disk - they're the benchmark payload."""
        await self.cleanup_task_emulator(task_id)
        return {'success': True}
