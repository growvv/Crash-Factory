"""
Device Farm Client - Cloud-based final differential + stability verification

This is the "slow, authoritative" tier of the two-level verification architecture:
local emulator does fast iteration, and once a repro script looks stable, it gets
submitted here for a batch job that runs it N times against the buggy build and
N times against the fixed build on real cloud infrastructure.

Batch execution model (not interactive): submit_batch_job() uploads an APK +
an instrumented test APK, the backend queues and runs it, and results are
retrieved later via poll_job() / fetch results. There is no live device control
here - see local_emulator_client.py for the interactive iteration loop.

Backend is pluggable via DeviceFarmClient.create(backend=...). Concrete backends
(Firebase Test Lab, AWS Device Farm) are stubbed pending a decision on which
provider to wire up for real; MockDeviceFarmBackend lets the rest of the
pipeline (Repro agent, orchestrator, verification scripts) be developed and
tested without cloud credentials.
"""

import abc
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


logger = logging.getLogger(__name__)


@dataclass
class DeviceFarmJobSpec:
    """Specification for a single differential verification batch job."""
    task_id: str
    apk_path: Path              # app build under test (buggy OR fixed)
    test_apk_path: Path         # instrumented test APK containing the repro script
    build_variant: str          # 'buggy' or 'fixed'
    runs: int = 3               # stability gate: N consecutive runs
    device_model: str = "default"
    api_level: int = 33
    timeout_seconds: int = 900


@dataclass
class DeviceFarmRunResult:
    """Result of a single run within a batch job."""
    run_index: int
    crashed: bool
    matched_signature: bool
    logcat_path: Optional[Path] = None
    video_path: Optional[Path] = None
    raw_status: str = "unknown"


@dataclass
class DeviceFarmJobResult:
    """Aggregated result of a batch job (N runs for one build variant)."""
    job_id: str
    task_id: str
    build_variant: str
    runs: List[DeviceFarmRunResult] = field(default_factory=list)
    backend: str = "unknown"

    @property
    def hit_count(self) -> int:
        return sum(1 for r in self.runs if r.matched_signature)

    @property
    def total_runs(self) -> int:
        return len(self.runs)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'job_id': self.job_id,
            'task_id': self.task_id,
            'build_variant': self.build_variant,
            'backend': self.backend,
            'hit_count': self.hit_count,
            'total_runs': self.total_runs,
            'runs': [
                {
                    'run_index': r.run_index,
                    'crashed': r.crashed,
                    'matched_signature': r.matched_signature,
                    'logcat_path': str(r.logcat_path) if r.logcat_path else None,
                    'video_path': str(r.video_path) if r.video_path else None,
                    'raw_status': r.raw_status,
                }
                for r in self.runs
            ],
        }


class DeviceFarmBackend(abc.ABC):
    """
    Abstract backend interface. All Device Farm providers implement this.

    The interface is intentionally batch-shaped: submit a job, poll it,
    retrieve results. No backend exposes a live/interactive session - that
    would require e.g. AWS Device Farm's Remote Access Session, which is
    designed for manual human debugging, not programmatic agent loops.
    """

    name: str = "abstract"

    @abc.abstractmethod
    def submit_job(self, spec: DeviceFarmJobSpec) -> str:
        """Submit a batch job. Returns a backend-specific job_id."""
        raise NotImplementedError

    @abc.abstractmethod
    def poll_job(self, job_id: str) -> str:
        """Return a coarse status: 'pending' | 'running' | 'completed' | 'failed'."""
        raise NotImplementedError

    @abc.abstractmethod
    def fetch_result(self, job_id: str, spec: DeviceFarmJobSpec) -> DeviceFarmJobResult:
        """Fetch and parse results for a completed job."""
        raise NotImplementedError


class FirebaseTestLabBackend(DeviceFarmBackend):
    """
    Firebase Test Lab backend (stub).

    Real implementation would shell out to `gcloud firebase test android run`
    with --type instrumentation, poll via `gcloud firebase test android
    matrices describe`, and pull results (logcat, videos) from the GCS
    results bucket. Left unimplemented until FTL vs AWS Device Farm is
    decided - see device_farm_client.py module docstring.
    """

    name = "firebase_test_lab"

    def submit_job(self, spec: DeviceFarmJobSpec) -> str:
        raise NotImplementedError(
            "FirebaseTestLabBackend.submit_job: wire up `gcloud firebase test android run` "
            "once Firebase Test Lab is selected as the backend."
        )

    def poll_job(self, job_id: str) -> str:
        raise NotImplementedError(
            "FirebaseTestLabBackend.poll_job: wire up `gcloud firebase test android matrices describe`."
        )

    def fetch_result(self, job_id: str, spec: DeviceFarmJobSpec) -> DeviceFarmJobResult:
        raise NotImplementedError(
            "FirebaseTestLabBackend.fetch_result: pull logcat/video from the GCS results bucket "
            "and run it through crash_signature_matcher."
        )


class AWSDeviceFarmBackend(DeviceFarmBackend):
    """
    AWS Device Farm backend (stub).

    Real implementation would use boto3's `devicefarm` client:
    create_upload -> schedule_run (test type INSTRUMENTATION) -> poll
    get_run -> list_artifacts for logcat/video. Left unimplemented until
    AWS Device Farm vs Firebase Test Lab is decided.
    """

    name = "aws_device_farm"

    def submit_job(self, spec: DeviceFarmJobSpec) -> str:
        raise NotImplementedError(
            "AWSDeviceFarmBackend.submit_job: wire up boto3 devicefarm create_upload + schedule_run "
            "once AWS Device Farm is selected as the backend."
        )

    def poll_job(self, job_id: str) -> str:
        raise NotImplementedError(
            "AWSDeviceFarmBackend.poll_job: wire up boto3 devicefarm get_run."
        )

    def fetch_result(self, job_id: str, spec: DeviceFarmJobSpec) -> DeviceFarmJobResult:
        raise NotImplementedError(
            "AWSDeviceFarmBackend.fetch_result: wire up boto3 devicefarm list_artifacts "
            "and run logcat through crash_signature_matcher."
        )


class MockDeviceFarmBackend(DeviceFarmBackend):
    """
    In-process mock backend for developing/testing the pipeline without cloud
    credentials or API costs. Delegates each "run" to the local emulator
    client if one is provided, otherwise simulates deterministic results.

    This lets Builder/Repro/orchestrator code and the check_differential.py
    verification script be fully exercised in CI or on a dev machine before
    a real cloud backend is wired up.
    """

    name = "mock"

    def __init__(self, local_runner: Optional[Any] = None):
        """
        Args:
            local_runner: optional object with a `run_once(apk_path, test_apk_path) ->
                (crashed: bool, logcat_text: str)` method, e.g. LocalEmulatorClient.
                If omitted, fetch_result synthesizes a fixed pattern for testing.
        """
        self._local_runner = local_runner
        self._jobs: Dict[str, DeviceFarmJobSpec] = {}

    def submit_job(self, spec: DeviceFarmJobSpec) -> str:
        job_id = f"mock-{uuid.uuid4().hex[:12]}"
        self._jobs[job_id] = spec
        logger.info(f"[MockDeviceFarmBackend] submitted job {job_id} for task={spec.task_id} variant={spec.build_variant}")
        return job_id

    def poll_job(self, job_id: str) -> str:
        return "completed" if job_id in self._jobs else "failed"

    def fetch_result(self, job_id: str, spec: DeviceFarmJobSpec) -> DeviceFarmJobResult:
        from .crash_signature_matcher import CrashSignatureMatcher

        result = DeviceFarmJobResult(job_id=job_id, task_id=spec.task_id, build_variant=spec.build_variant, backend=self.name)
        signature_path = spec.apk_path.parent / "crash_signature.json"
        matcher = CrashSignatureMatcher.from_file(signature_path) if signature_path.exists() else None

        for i in range(spec.runs):
            if self._local_runner is not None:
                crashed, logcat_text = self._local_runner.run_once(spec.apk_path, spec.test_apk_path)
            else:
                # Deterministic synthetic behavior: buggy variant "crashes", fixed does not.
                crashed = (spec.build_variant == "buggy")
                logcat_text = "FATAL EXCEPTION: main\n" if crashed else ""

            matched = matcher.matches(logcat_text) if matcher else crashed
            result.runs.append(DeviceFarmRunResult(
                run_index=i,
                crashed=crashed,
                matched_signature=matched,
                raw_status="completed",
            ))

        return result


class DeviceFarmClient:
    """
    High-level client used by the orchestrator / check_differential.py.

    Wraps a DeviceFarmBackend and implements the submit -> poll -> fetch
    workflow plus the stability-gate decision (N/N buggy, 0/N fixed).
    """

    def __init__(self, backend: DeviceFarmBackend, poll_interval_seconds: float = 5.0):
        self.backend = backend
        self.poll_interval_seconds = poll_interval_seconds

    @classmethod
    def create(cls, backend: str = "mock", **backend_kwargs) -> "DeviceFarmClient":
        """
        Factory. `backend` is one of: 'mock', 'firebase_test_lab', 'aws_device_farm'.
        Which real backend to use is still an open decision - default is 'mock'
        so the rest of the system is not blocked on it.
        """
        backends: Dict[str, type] = {
            "mock": MockDeviceFarmBackend,
            "firebase_test_lab": FirebaseTestLabBackend,
            "aws_device_farm": AWSDeviceFarmBackend,
        }
        if backend not in backends:
            raise ValueError(f"Unknown Device Farm backend: {backend}. Choose from {list(backends)}")
        return cls(backend=backends[backend](**backend_kwargs))

    def run_job_blocking(self, spec: DeviceFarmJobSpec, max_wait_seconds: int = 1800) -> DeviceFarmJobResult:
        """Submit a job and block until it completes (or times out)."""
        job_id = self.backend.submit_job(spec)
        elapsed = 0.0
        while elapsed < max_wait_seconds:
            status = self.backend.poll_job(job_id)
            if status == "completed":
                return self.backend.fetch_result(job_id, spec)
            if status == "failed":
                raise RuntimeError(f"Device Farm job {job_id} failed (backend={self.backend.name})")
            time.sleep(self.poll_interval_seconds)
            elapsed += self.poll_interval_seconds
        raise TimeoutError(f"Device Farm job {job_id} did not complete within {max_wait_seconds}s")

    def run_differential_verification(
        self,
        task_id: str,
        buggy_apk: Path,
        fixed_apk: Path,
        test_apk_path: Path,
        runs: int = 3,
        max_wait_seconds: int = 1800,
    ) -> Dict[str, Any]:
        """
        Run the full differential + stability gate:
        - buggy build: signature must match in ALL `runs` runs
        - fixed build: signature must match in ZERO of `runs` runs

        Returns a dict with both DeviceFarmJobResult payloads plus the final
        pass/fail decision, suitable for writing to
        .agent_state/repro_output/device_farm_result.json.
        """
        buggy_spec = DeviceFarmJobSpec(task_id=task_id, apk_path=buggy_apk, test_apk_path=test_apk_path,
                                        build_variant="buggy", runs=runs)
        fixed_spec = DeviceFarmJobSpec(task_id=task_id, apk_path=fixed_apk, test_apk_path=test_apk_path,
                                        build_variant="fixed", runs=runs)

        buggy_result = self.run_job_blocking(buggy_spec, max_wait_seconds)
        fixed_result = self.run_job_blocking(fixed_spec, max_wait_seconds)

        buggy_pass = buggy_result.hit_count == runs
        fixed_pass = fixed_result.hit_count == 0
        stable = buggy_pass and fixed_pass

        return {
            'task_id': task_id,
            'runs_per_variant': runs,
            'buggy': buggy_result.to_dict(),
            'fixed': fixed_result.to_dict(),
            'buggy_pass': buggy_pass,
            'fixed_pass': fixed_pass,
            'stable': stable,
        }


def load_device_farm_client_from_config(config: Dict[str, Any]) -> DeviceFarmClient:
    """Build a DeviceFarmClient from config.yaml's `device_farm` section."""
    df_config = config.get('device_farm', {})
    backend = df_config.get('backend', 'mock')
    poll_interval = df_config.get('poll_interval_seconds', 5.0)
    return DeviceFarmClient.create(backend=backend, **{}) if backend == "mock" else \
        DeviceFarmClient(backend=DeviceFarmClient.create(backend=backend).backend, poll_interval_seconds=poll_interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    client = DeviceFarmClient.create(backend="mock")
    result = client.run_differential_verification(
        task_id="demo-task",
        buggy_apk=Path("build/buggy.apk"),
        fixed_apk=Path("build/fixed.apk"),
        test_apk_path=Path("repro/repro_test.apk"),
        runs=3,
    )
    print(json.dumps(result, indent=2))
