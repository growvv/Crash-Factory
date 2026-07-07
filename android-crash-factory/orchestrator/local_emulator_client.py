"""
Local Emulator Client - Fast Iteration Layer

Manages a headless Android Virtual Device (AVD) running inside the dev-env
Docker image. This is the *fast* layer of the two-level verification
architecture: Repro agent iterates against this in a tight loop (seconds per
attempt), and only escalates to the cloud Device Farm (device_farm_client.py)
once a candidate repro script looks stable here.

Design notes:
- One AVD per concurrent `repro` agent slot (see config.yaml agents.limits.repro).
  Each task gets an emulator instance keyed by task_id, using a distinct
  ADB server port / emulator console port pair to avoid collisions.
- Snapshot-based reset: instead of a full cold boot between buggy/fixed
  attempts, we boot once and save an AVD snapshot ("clean_boot"), then
  restore that snapshot before each install to get a fast, deterministic
  starting state.
- This module does not know anything about *what* a crash looks like -
  it only manages the device and captures raw logcat. Signature matching
  is crash_signature_matcher.py's job.
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Dict, Any


# Ports are chosen per task_id so multiple emulators can run concurrently.
BASE_CONSOLE_PORT = 5554
BASE_ADB_PORT = 5555
PORT_STRIDE = 10  # each task gets a block of 10 ports to stay clear of neighbors


@dataclass
class EmulatorHandle:
    task_id: str
    avd_name: str
    console_port: int
    adb_serial: str
    process: Optional[asyncio.subprocess.Process] = None
    booted: bool = False


class LocalEmulatorClient:
    """
    Manages headless AVD lifecycle and script execution for one task.

    Usage:
        client = LocalEmulatorClient(config, task_id="task_0001")
        await client.ensure_avd()
        await client.start()
        await client.wait_for_boot()
        await client.save_clean_snapshot()
        ...
        result = await client.run_attempt(apk_path, repro_script_path, working_dir)
        ...
        await client.stop()
    """

    def __init__(self, config: Dict[str, Any], task_id: str):
        self.config = config
        self.task_id = task_id
        self.logger = logging.getLogger(__name__)

        emu_cfg = config.get('emulator', {})
        self.base_avd_name = emu_cfg.get('avd_name', 'crash_factory_avd')
        self.api_level = emu_cfg.get('api_level', 33)
        self.arch = emu_cfg.get('arch', 'x86_64')
        self.boot_timeout = emu_cfg.get('boot_timeout_seconds', 180)

        # Derive a stable, collision-free port pair from task_id
        slot = abs(hash(task_id)) % 50
        console_port = BASE_CONSOLE_PORT + slot * PORT_STRIDE
        adb_port = console_port + 1

        self.handle = EmulatorHandle(
            task_id=task_id,
            avd_name=f"{self.base_avd_name}_{task_id}",
            console_port=console_port,
            adb_serial=f"emulator-{console_port}",
        )
        self._snapshot_saved = False

    async def _run(self, cmd: list, timeout: Optional[int] = None) -> Dict[str, Any]:
        self.logger.debug(f"[{self.task_id}] $ {' '.join(cmd)}")
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return {'success': False, 'stdout': '', 'stderr': 'timeout', 'returncode': -1}
        return {
            'success': proc.returncode == 0,
            'stdout': stdout.decode(errors='replace'),
            'stderr': stderr.decode(errors='replace'),
            'returncode': proc.returncode,
        }

    async def ensure_avd(self) -> None:
        """Create the per-task AVD if it doesn't already exist."""
        check = await self._run(['avdmanager', 'list', 'avd'])
        if self.handle.avd_name in check.get('stdout', ''):
            return

        package = f"system-images;android-{self.api_level};google_apis;{self.arch}"
        result = await self._run([
            'avdmanager', 'create', 'avd',
            '--name', self.handle.avd_name,
            '--package', package,
            '--device', 'pixel_6',
            '--force',
        ], timeout=120)
        if not result['success']:
            raise RuntimeError(f"Failed to create AVD {self.handle.avd_name}: {result['stderr']}")

    async def start(self) -> None:
        """Launch the emulator headlessly on this task's dedicated ports."""
        cmd = [
            'emulator', '-avd', self.handle.avd_name,
            '-no-window', '-no-audio', '-no-boot-anim',
            '-port', str(self.handle.console_port),
            '-gpu', 'swiftshader_indirect',
            '-no-snapshot-save' if not self._snapshot_saved else '-snapshot', 'clean_boot',
        ]
        self.handle.process = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL
        )
        await self._run(['adb', 'connect', self.handle.adb_serial])

    async def wait_for_boot(self) -> bool:
        """Poll `adb shell getprop sys.boot_completed` until boot finishes or timeout."""
        deadline = time.monotonic() + self.boot_timeout
        while time.monotonic() < deadline:
            result = await self._run([
                'adb', '-s', self.handle.adb_serial,
                'shell', 'getprop', 'sys.boot_completed'
            ], timeout=10)
            if result['success'] and result['stdout'].strip() == '1':
                self.handle.booted = True
                return True
            await asyncio.sleep(2)
        return False

    async def save_clean_snapshot(self) -> None:
        """Save a 'clean_boot' snapshot so subsequent attempts can reset fast."""
        await self._run([
            'adb', '-s', self.handle.adb_serial,
            'emu', 'avd', 'snapshot', 'save', 'clean_boot'
        ], timeout=60)
        self._snapshot_saved = True

    async def reset_to_clean_snapshot(self) -> None:
        """Restore the clean_boot snapshot instead of a full cold restart."""
        if not self._snapshot_saved:
            return
        await self._run([
            'adb', '-s', self.handle.adb_serial,
            'emu', 'avd', 'snapshot', 'load', 'clean_boot'
        ], timeout=60)
        await self.wait_for_boot()

    async def install_apk(self, apk_path: Path) -> Dict[str, Any]:
        return await self._run([
            'adb', '-s', self.handle.adb_serial, 'install', '-r', '-g', str(apk_path)
        ], timeout=120)

    async def uninstall_package(self, package_name: str) -> Dict[str, Any]:
        return await self._run([
            'adb', '-s', self.handle.adb_serial, 'uninstall', package_name
        ], timeout=60)

    async def clear_logcat(self) -> None:
        await self._run(['adb', '-s', self.handle.adb_serial, 'logcat', '-c'], timeout=10)

    async def dump_logcat(self) -> str:
        result = await self._run([
            'adb', '-s', self.handle.adb_serial, 'logcat', '-d', '-v', 'threadtime'
        ], timeout=30)
        return result.get('stdout', '')

    async def run_repro_script(
        self, repro_script_path: Path, working_dir: Path, timeout: int = 300
    ) -> Dict[str, Any]:
        """
        Execute the agent-authored repro script against this emulator.

        The script is a Python file that drives the device via adb/uiautomator
        (ANDROID_SERIAL env var tells it which device to target). It's expected
        to exit 0 on "actions completed" (not "crash detected" - crash detection
        happens by scanning logcat afterwards via crash_signature_matcher).
        """
        env_cmd = ['python3', str(repro_script_path)]
        proc = await asyncio.create_subprocess_exec(
            *env_cmd,
            cwd=str(working_dir),
            env={'ANDROID_SERIAL': self.handle.adb_serial, **_inherit_path_env()},
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            return {
                'success': proc.returncode == 0,
                'stdout': stdout.decode(errors='replace'),
                'stderr': stderr.decode(errors='replace'),
                'returncode': proc.returncode,
            }
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return {'success': False, 'stdout': '', 'stderr': 'repro script timeout', 'returncode': -1}

    async def run_attempt(
        self, apk_path: Path, package_name: str, repro_script_path: Path,
        working_dir: Path, script_timeout: int = 300
    ) -> Dict[str, Any]:
        """
        One full attempt: reset -> install -> clear logcat -> run script -> dump logcat.

        Returns dict with 'logcat', 'script_result', and 'install_result' for the
        Repro agent / crash_signature_matcher to inspect.
        """
        await self.reset_to_clean_snapshot()
        install_result = await self.install_apk(apk_path)
        if not install_result['success']:
            return {
                'install_result': install_result,
                'script_result': None,
                'logcat': '',
            }

        await self.clear_logcat()
        script_result = await self.run_repro_script(repro_script_path, working_dir, timeout=script_timeout)
        logcat = await self.dump_logcat()
        await self.uninstall_package(package_name)

        return {
            'install_result': install_result,
            'script_result': script_result,
            'logcat': logcat,
        }

    async def stop(self) -> None:
        """Terminate the emulator process for this task."""
        await self._run(['adb', '-s', self.handle.adb_serial, 'emu', 'kill'], timeout=15)
        if self.handle.process:
            try:
                self.handle.process.terminate()
                await asyncio.wait_for(self.handle.process.wait(), timeout=10)
            except (asyncio.TimeoutError, ProcessLookupError):
                pass


def _inherit_path_env() -> Dict[str, str]:
    import os
    return {'PATH': os.environ.get('PATH', '')}
