"""
Async Orchestrator - Main Android Crash Task Pipeline

Coordinates all agents and automatic scripts to construct one verified
crash-reproduction benchmark item per task_id. Ported from CVE-Factory's
async_orchestrator.py; the CVE-specific Docker vulnerable/solution
verification loop is replaced with:

    Miner -> Generator -> Builder (dual APK, fix-retry loop)
    -> Repro (local emulator iteration -> Device Farm differential gate)
    -> Curator (difficulty + coverage balancing)
    -> Checker (final validation + leakage cleanup)

The core orchestration patterns (semaphore-based concurrency, session pooling,
XML feedback routing, retry-with-cap) are unchanged from CVE-Factory - they
were already domain-agnostic.
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import yaml

from .agent_runner import AgentRunner
from .tool_controller import AgentType
from .script_executor import ScriptExecutor
from .file_state_manager import FileStateManager
from .feedback_processor import FeedbackProcessor, FeedbackIssue
from .crash_signature_matcher import CrashSignature
from .models import (
    AgentResult,
    PhaseDefinition,
    PhaseRecord,
    AndroidTaskStatus,
    PHASE_DEFINITIONS,
)


class AsyncOrchestrator:
    """
    Main orchestrator for the Android Crash Factory pipeline.

    Responsibilities:
    - Load candidate task seeds (issue/fix-PR pointers) from task_seeds/
    - Create per-task working directories
    - Run agents in sequence, with automatic scripts driving Gradle/emulator/
      Device Farm operations that agents shouldn't be trusted to self-judge
    - Handle failures, retries, and feedback routing between agents
    - Track and persist progress per task
    """

    def __init__(self, config_path: str = "config.yaml", task_seed_dir: str = None):
        self.config = self._load_config(config_path)

        self.base_dir = Path(__file__).parent.parent
        self.task_seed_dir = Path(task_seed_dir) if task_seed_dir else self.base_dir / "task_seeds"
        self.android_tasks_dir = Path(self.config['paths']['android_tasks_dir'])
        self.logs_dir = Path(self.config['paths']['logs_dir'])

        self.android_tasks_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        self._setup_logging()
        self.logger = logging.getLogger(__name__)

        self.agent_runner = AgentRunner(self.config)
        self.script_executor = ScriptExecutor(self.config)

        self.tasks: Dict[str, AndroidTaskStatus] = {}
        self.session_pools: Dict[str, Dict[AgentType, str]] = {}
        self.file_state_managers: Dict[str, FileStateManager] = {}

        self.agent_semaphores: Dict[AgentType, asyncio.Semaphore] = {}
        self._init_agent_semaphores()

        # Separate semaphore for Device Farm submissions - independent of the
        # Repro agent concurrency limit, since it tracks a scarcer/costlier
        # resource (provider quota), not local compute.
        df_config = self.config.get('device_farm', {})
        self.device_farm_semaphore = asyncio.Semaphore(df_config.get('max_concurrent_jobs', 2))

        self._repro_results: Dict[str, Dict[str, Any]] = {}
        self._build_results: Dict[str, Dict[str, Any]] = {}

        self.logger.info("AsyncOrchestrator initialized")

    # =========================================================================
    # Setup
    # =========================================================================

    def _init_agent_semaphores(self) -> None:
        agent_limits = self.config.get('agents', {}).get('limits', {})
        for agent_type in AgentType:
            limit = agent_limits.get(agent_type.value, 5)
            self.agent_semaphores[agent_type] = asyncio.Semaphore(limit)
            self.logger.debug(f"Agent semaphore: {agent_type.value} = {limit}")

    def _setup_logging(self) -> None:
        root_logger = logging.getLogger()
        has_file_handler = any(isinstance(h, logging.FileHandler) for h in root_logger.handlers)
        if has_file_handler:
            return

        log_level = self.config.get('logging', {}).get('level', 'INFO')
        level = getattr(logging, log_level.upper(), logging.INFO)

        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        root_logger.setLevel(level)
        root_logger.handlers.clear()

        console_handler = logging.StreamHandler()
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = self.logs_dir / f"orchestrator_{timestamp}.log"
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)

    def _log_phase(self, task_id: str, phase_num: int, phase_name: str) -> None:
        timestamp = datetime.now().isoformat()
        log_file = self.android_tasks_dir / task_id / ".logs" / "timestamps.log"
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with open(log_file, 'a') as f:
            f.write(f"[{timestamp}] Phase {phase_num}: {phase_name}\n")
        self.logger.info(f"[{task_id}] Phase {phase_num}: {phase_name}")

    # =========================================================================
    # Session management (unchanged pattern from CVE-Factory)
    # =========================================================================

    async def _get_or_create_session(self, agent_type: AgentType, task_id: str, working_dir: Path) -> str:
        if task_id not in self.session_pools:
            self.session_pools[task_id] = {}
        session_pool = self.session_pools[task_id]

        if agent_type in session_pool:
            session_id = session_pool[agent_type]
            if session_id in self.agent_runner.sessions:
                session = self.agent_runner.sessions[session_id]
                is_alive = False
                try:
                    if (session.sdk_client and
                        hasattr(session.sdk_client, '_transport') and
                        session.sdk_client._transport and
                        hasattr(session.sdk_client._transport, '_process') and
                        session.sdk_client._transport._process and
                        session.sdk_client._transport._process.returncode is None):
                        is_alive = True
                except Exception:
                    pass

                if is_alive:
                    return session_id
                else:
                    self.logger.warning(f"[{task_id}] SDK client for {agent_type.value} is dead, creating new session")
                    try:
                        await self.agent_runner.close_session(session_id)
                    except Exception as e:
                        self.logger.debug(f"Error closing dead session: {e}")
                    del session_pool[agent_type]

        session_id = await self.agent_runner.create_session(
            agent_type=agent_type, task_id=task_id, working_dir=working_dir,
            metadata={'phase': agent_type.value, 'task_id': task_id}
        )
        session_pool[agent_type] = session_id
        return session_id

    def _record_phase(self, task_id: str, name: str, started_at: datetime, status: str,
                       attempts: int = 1, feedbacks: List[FeedbackIssue] = None) -> None:
        self.tasks[task_id].add_phase(
            name=name, started_at=started_at, completed_at=datetime.now(),
            attempts=attempts, status=status, feedbacks=feedbacks or []
        )

    def _save_task_status(self, task_id: str) -> None:
        task = self.tasks.get(task_id)
        if task and task.working_dir:
            logs_dir = task.working_dir / ".logs"
            logs_dir.mkdir(parents=True, exist_ok=True)
            with open(logs_dir / "task_status.json", 'w') as f:
                json.dump(task.to_dict(), f, indent=2)

    def _get_file_state_manager(self, task_id: str, working_dir: Path) -> FileStateManager:
        if task_id not in self.file_state_managers:
            self.file_state_managers[task_id] = FileStateManager(working_dir)
        return self.file_state_managers[task_id]

    async def _execute_agent_message(self, agent_type: AgentType, task_id: str,
                                       working_dir: Path, message: str) -> Dict[str, Any]:
        semaphore = self.agent_semaphores[agent_type]
        timeout = self.config.get('agents', {}).get('timeouts', {}).get(agent_type.value, 600)

        async with semaphore:
            session_id = await self._get_or_create_session(agent_type, task_id, working_dir)
            result = await self.agent_runner.run_message(session_id, message, timeout)
            return result

    # =========================================================================
    # Generic agent phase runner (Miner / Generator / Curator / Checker)
    # =========================================================================

    async def _run_agent(
        self, phase_key: str, task_id: str, working_dir: Path,
        task_seed_content: Optional[str] = None, custom_message: Optional[str] = None,
        is_retry: bool = False,
    ) -> AgentResult:
        definition = PHASE_DEFINITIONS[phase_key]
        agent_type = definition.agent_type
        max_retries = self.config.get('orchestrator', {}).get('max_retries', 3)

        for dir_path in definition.output_dirs:
            (working_dir / dir_path).mkdir(parents=True, exist_ok=True)

        missing_files: List[str] = []
        last_error: Optional[str] = None

        for attempt in range(1, max_retries + 1):
            phase_started_at = datetime.now()

            if attempt == 1:
                message = custom_message or self._prepare_initial_message(
                    agent_type, task_id, working_dir, task_seed_content
                )
                if not is_retry:
                    self._log_phase(task_id, definition.phase_num, definition.phase_name)
            else:
                message = self._format_missing_files_message(missing_files)
                self.logger.info(f"[{task_id}] Retrying {phase_key} (attempt {attempt}/{max_retries}) for missing: {missing_files}")

            result = await self._execute_agent_message(agent_type, task_id, working_dir, message)

            if definition.required_files:
                missing_files = [f for f in definition.required_files if not (working_dir / f).exists()]
                if missing_files:
                    self.logger.warning(f"[{task_id}] {phase_key} missing output files: {missing_files}")
                    last_error = f"Missing required files: {missing_files}"
                    continue

            feedback_success = await self._process_agent_feedback(
                agent_type, task_id, working_dir, phase_started_at, attempt
            )

            if not feedback_success:
                last_error = f"{phase_key} agent reported error or has unresolved issues"
                self.logger.error(f"[{task_id}] {last_error}")
                return AgentResult.fail(last_error, phase_key, attempt)

            self.logger.info(f"[{task_id}] {phase_key} completed successfully")
            return AgentResult.ok(phase_key, attempt)

        last_error = f"{phase_key} failed after {max_retries} attempts, missing: {missing_files}"
        self.logger.error(f"[{task_id}] {last_error}")
        return AgentResult.fail(last_error, phase_key, max_retries, missing_files)

    def _prepare_initial_message(self, agent_type: AgentType, task_id: str, working_dir: Path,
                                   task_seed_content: Optional[str] = None) -> str:
        workdir_info = f"Your working directory is `{working_dir.resolve()}`. All files you need to read or create are relative to this path.\n\n"
        no_mock = "CRITICAL: Do NOT use mock, stub, or synthetic crash logic. The crash must be a genuine bug in the real app, reproduced against the real built APK."
        no_leakage = "CRITICAL: Do NOT let fix-diff or patch content leak into files visible to the Builder agent or into the final task.yaml."

        messages = {
            AgentType.MINER: f"""{workdir_info}You are researching candidate crash task {task_id}.

Below is the seed information (issue link, repo, and/or fix-PR pointer):

---
{task_seed_content if task_seed_content else '[seed content will be provided]'}
---

Research this candidate thoroughly and create the required output files.

{no_mock}
""",

            AgentType.GENERATOR: f"""{workdir_info}You are generating the task specification and repro template for {task_id}.

The Miner has completed research. Review its output and create:
1. task.yaml - a realistic bug-report style description (no fix hints)
2. repro/crash_signature.json - the target crash signature (exception type + throwing method, or ANR reason)
3. repro/repro_script.py - a starting-point UI-automation script (Repro agent will iterate on this)

{no_leakage}
""",

            AgentType.BUILDER: f"""{workdir_info}You are building the dual-version APKs (buggy + fixed) for {task_id}.

Review the provided specifications (public.md, for_builder.md) and produce working
Gradle builds for both the buggy commit and the fixed commit.

CRITICAL: You cannot see repro/ (blind building) - build a faithful environment
based only on the app's own requirements, not on how it will be tested.
""",

            AgentType.REPRO: f"""{workdir_info}You are reproducing the crash for {task_id}.

Iterate on repro/repro_script.py against the local emulator using
`python ../../scripts/check_local_smoke.py` until it reliably triggers the
target crash signature on the buggy build and not on the fixed build.
Once locally stable, the orchestrator will escalate to the Device Farm for
final confirmation.

{no_mock}
""",

            AgentType.CURATOR: f"""{workdir_info}You are scoring and balancing task {task_id} for benchmark inclusion.

Compute the multi-dimensional difficulty score and assess whether this task's
crash type/domain/API-level improves or worsens the overall benchmark's
distribution balance. Write your decision and rationale.
""",
        }

        return messages.get(agent_type, f"{workdir_info}Process {task_id}.").strip()

    def _format_missing_files_message(self, missing_files: List[str]) -> str:
        return f"""
Your previous attempt did not create all required files. Please create the missing files:

Missing files:
{chr(10).join(f'- {f}' for f in missing_files)}

Please continue and create these files now.
""".strip()

    # =========================================================================
    # Feedback processing (unchanged pattern from CVE-Factory)
    # =========================================================================

    async def _process_agent_feedback(
        self, agent_type: AgentType, task_id: str, working_dir: Path,
        phase_started_at: datetime, attempts: int, feedback_depth: int = 0,
    ) -> bool:
        max_feedback_depth = self.config.get('orchestrator', {}).get('max_feedback_depth', 3)
        if feedback_depth >= max_feedback_depth:
            self.logger.error(f"[{task_id}] Feedback depth limit exceeded for {agent_type.value}")
            return False

        file_state_manager = self._get_file_state_manager(task_id, working_dir)
        feedback_processor = FeedbackProcessor(working_dir)

        file_state_manager.update_file_states(agent_type)
        agent_result = feedback_processor.parse_agent_result_xml(agent_type)
        feedbacks = agent_result.issues or []

        phase_status = 'completed' if agent_result.status == "success" else 'failed'
        if agent_result.status == "pause":
            phase_status = 'paused'
        self._record_phase(task_id, agent_type.value, phase_started_at, phase_status, attempts, feedbacks)

        if agent_result.status == "success":
            return True

        if agent_result.status == "error":
            is_xml_error = any(
                issue.name == "xml_parse_error" or "xml" in issue.name.lower()
                for issue in (agent_result.issues or [])
            )
            if is_xml_error:
                retry_message = f"""
Your result XML file has a parsing error: {agent_result.message}
Please regenerate the {agent_type.value}-res.xml file with valid XML format.
Wrap all text content in <![CDATA[...]]> to avoid parsing issues.
""".strip()
                try:
                    result = await self._execute_agent_message(agent_type, task_id, working_dir, retry_message)
                    if result['status'] == 'completed':
                        agent_result = feedback_processor.parse_agent_result_xml(agent_type)
                        if agent_result.status == "success":
                            return True
                        elif agent_result.status == "error":
                            return False
                    else:
                        return False
                except Exception as e:
                    self.logger.error(f"[{task_id}] Error asking agent to fix XML: {e}")
                    return False
            else:
                self.logger.error(f"[{task_id}] {agent_type.value} encountered error: {agent_result.message}")
                return False

        if agent_result.status == "pause" and agent_result.issues:
            resolved_count = 0
            for issue in agent_result.issues:
                responsible_agent = file_state_manager.find_responsible_agent(issue.name)
                if responsible_agent is None or responsible_agent == agent_type:
                    continue

                feedback_started_at = datetime.now()
                try:
                    message = feedback_processor.format_feedback_message(issue, agent_type, responsible_agent)
                    result = await self._execute_agent_message(responsible_agent, task_id, working_dir, message)
                    if result['status'] == 'completed':
                        file_state_manager.update_file_states(responsible_agent)
                        self._record_phase(task_id, responsible_agent.value, feedback_started_at, 'completed', 1, [issue])
                        resolved_count += 1
                    else:
                        self._record_phase(task_id, responsible_agent.value, feedback_started_at, 'failed', 1, [issue])
                except Exception as e:
                    self.logger.error(f"[{task_id}] Error sending feedback to {responsible_agent.value}: {e}")
                    self._record_phase(task_id, responsible_agent.value, feedback_started_at, 'failed', 1, [issue])

            if resolved_count > 0:
                retry_started_at = datetime.now()
                try:
                    message = "The issues you reported have been addressed. Please continue with your original task."
                    result = await self._execute_agent_message(agent_type, task_id, working_dir, message)
                    if result['status'] == 'completed':
                        return await self._process_agent_feedback(
                            agent_type, task_id, working_dir, retry_started_at, 1, feedback_depth + 1
                        )
                    else:
                        self._record_phase(task_id, agent_type.value, retry_started_at, 'failed')
                        return False
                except Exception as e:
                    self.logger.error(f"[{task_id}] Error retrying {agent_type.value}: {e}")
                    self._record_phase(task_id, agent_type.value, retry_started_at, 'failed')
                    return False

        return False

    async def _close_all_sessions_for_task(self, task_id: str) -> None:
        if task_id in self.session_pools:
            for agent_type, session_id in self.session_pools[task_id].items():
                try:
                    await self.agent_runner.close_session(session_id)
                except Exception as e:
                    self.logger.warning(f"[{task_id}] Error closing session for {agent_type.value}: {e}")
            del self.session_pools[task_id]

        if task_id in self.file_state_managers:
            del self.file_state_managers[task_id]

        await self.script_executor.cleanup_task_emulator(task_id)

    # =========================================================================
    # Builder phase: dual-version build with fix-and-retry loop
    # =========================================================================

    async def _run_phase_build(self, task_id: str, working_dir: Path) -> AgentResult:
        """
        Phase 3: Builder agent produces buggy_<repo>/ and fixed_<repo>/ checkouts,
        then this method drives Gradle for both variants. On build failure, the
        Builder agent gets the raw Gradle error log and retries (fix-and-retry
        loop, per AutoCrash's coding-agent Build Agent design) up to max_retries.
        """
        phase_started_at = datetime.now()
        self._log_phase(task_id, 3, "Builder - Dual-Version APK Construction")
        max_retries = self.config.get('orchestrator', {}).get('max_retries', 3)

        agent_result = await self._run_agent('builder', task_id, working_dir)
        if not agent_result.success:
            self._record_phase(task_id, 'build', phase_started_at, 'failed', agent_result.attempts)
            return agent_result

        last_error: Optional[str] = None
        for attempt in range(max_retries + 1):
            buggy_build = await self.script_executor.build_variant(working_dir, task_id, 'buggy')
            fixed_build = await self.script_executor.build_variant(working_dir, task_id, 'fixed')

            if buggy_build['success'] and fixed_build['success']:
                self._build_results[task_id] = {'buggy': buggy_build, 'fixed': fixed_build}
                self._record_phase(task_id, 'build', phase_started_at, 'completed', attempt + 1)
                return AgentResult.ok('build', attempt + 1)

            failed_variant = 'buggy' if not buggy_build['success'] else 'fixed'
            failed_log = buggy_build if not buggy_build['success'] else fixed_build
            last_error = f"Gradle build failed for {failed_variant} variant"
            self.logger.warning(f"[{task_id}] {last_error}")

            if attempt >= max_retries:
                break

            build_log_path = working_dir / ".agent_state" / "builder_output" / "build_error.md"
            build_log_path.parent.mkdir(parents=True, exist_ok=True)
            build_log_path.write_text(
                f"# Build Failure ({failed_variant} variant)\n\n"
                f"## stderr (tail)\n```\n{failed_log['stderr'][-4000:]}\n```\n\n"
                f"## stdout (tail)\n```\n{failed_log['stdout'][-2000:]}\n```\n"
            )

            retry_message = f"""
The Gradle build for the {failed_variant} variant failed. Details are in
.agent_state/builder_output/build_error.md. Diagnose the root cause (SDK
version mismatch, dependency resolution, deprecated API, missing config) and
fix it, then report success again.
""".strip()
            agent_result = await self._run_agent('builder', task_id, working_dir, custom_message=retry_message, is_retry=True)
            if not agent_result.success:
                last_error = agent_result.error
                break

        self._record_phase(task_id, 'build', phase_started_at, 'failed', max_retries + 1)
        return AgentResult.fail(last_error or "Build failed after all retries", 'build', max_retries + 1)

    # =========================================================================
    # Repro phase: local iteration -> Device Farm escalation
    # =========================================================================

    async def _run_phase_repro(self, task_id: str, working_dir: Path) -> AgentResult:
        """
        Phase 4: Repro agent iterates the repro script against the local
        emulator (fast, cheap). Once locally stable, this method escalates to
        the Device Farm for the authoritative differential + stability gate.
        A Device Farm failure/mismatch is fed back to the agent for further
        local iteration rather than treated as terminal, up to max_retries
        escalation rounds.
        """
        phase_started_at = datetime.now()
        self._log_phase(task_id, 4, "Repro - Local Iteration & Device Farm Confirmation")
        max_retries = self.config.get('orchestrator', {}).get('max_retries', 3)

        build = self._build_results.get(task_id)
        if not build:
            return AgentResult.fail("No build results found - Builder phase must run first", 'repro', 0)

        buggy_apk = await self.script_executor.locate_built_apk(Path(build['buggy']['repo_path']), 'buggy')
        fixed_apk = await self.script_executor.locate_built_apk(Path(build['fixed']['repo_path']), 'fixed')
        if not buggy_apk or not fixed_apk:
            return AgentResult.fail("Built APK not found in Gradle output", 'repro', 0)

        signature_path = working_dir / "repro" / "crash_signature.json"
        last_error: Optional[str] = None

        for attempt in range(max_retries + 1):
            agent_result = await self._run_agent(
                'repro', task_id, working_dir,
                custom_message=None if attempt == 0 else self._format_repro_retry_message(last_error),
                is_retry=(attempt > 0),
            )
            if not agent_result.success:
                last_error = agent_result.error
                break

            if not signature_path.exists():
                last_error = "repro/crash_signature.json missing after Repro agent run"
                continue
            signature = CrashSignature.from_dict(json.loads(signature_path.read_text()))

            package_name = json.loads(signature_path.read_text()).get('package')
            local_check = await self.script_executor.run_local_differential_check(
                task_id=task_id, buggy_apk=buggy_apk, fixed_apk=fixed_apk,
                package_name=package_name, repro_script_path=working_dir / "repro" / "repro_script.py",
                working_dir=working_dir, signature=signature,
            )

            if not local_check['passed']:
                last_error = f"Local differential check failed: {local_check}"
                self.logger.warning(f"[{task_id}] {last_error}")
                continue

            self.logger.info(f"[{task_id}] Local differential check passed, escalating to Device Farm")
            async with self.device_farm_semaphore:
                cloud_result = await self.script_executor.run_device_farm_differential(
                    task_id=task_id, buggy_apk=buggy_apk, fixed_apk=fixed_apk,
                    test_apk_path=working_dir / "repro" / "repro_script.py",
                )

            result_path = working_dir / ".agent_state" / "repro_output" / "device_farm_result.json"
            result_path.parent.mkdir(parents=True, exist_ok=True)
            result_path.write_text(json.dumps(cloud_result, indent=2))

            if cloud_result['stable']:
                self._repro_results[task_id] = cloud_result
                self._record_phase(task_id, 'repro', phase_started_at, 'completed', attempt + 1)
                return AgentResult.ok('repro', attempt + 1)

            last_error = f"Device Farm differential gate failed: buggy_pass={cloud_result['buggy_pass']} fixed_pass={cloud_result['fixed_pass']}"
            self.logger.warning(f"[{task_id}] {last_error}")

        self._record_phase(task_id, 'repro', phase_started_at, 'failed', max_retries + 1)
        return AgentResult.fail(last_error or "Repro failed after all retries", 'repro', max_retries + 1)

    def _format_repro_retry_message(self, last_error: Optional[str]) -> str:
        return f"""
The previous repro attempt did not pass verification.

Details: {last_error}

Analyze the local emulator logcat / Device Farm result and adjust the repro
script (path, locator, timing, detection, or precondition adjustments), then
try again.
""".strip()

    # =========================================================================
    # Checker phase
    # =========================================================================

    async def _run_phase_check(self, task_id: str, working_dir: Path) -> AgentResult:
        phase_started_at = datetime.now()
        self._log_phase(task_id, 6, "Checker - Final Validation & Leakage Cleanup")
        max_retries = self.config.get('orchestrator', {}).get('max_retries', 3)

        last_error: Optional[str] = None
        for attempt in range(max_retries + 1):
            agent_result = await self._run_agent(
                'checker', task_id, working_dir,
                custom_message=None if attempt == 0 else f"Previous check attempt did not pass: {last_error}. Continue fixing.",
                is_retry=(attempt > 0),
            )
            if agent_result.success:
                self._record_phase(task_id, 'check', phase_started_at, 'completed', attempt + 1)
                return AgentResult.ok('check', attempt + 1)
            last_error = agent_result.error

        self._record_phase(task_id, 'check', phase_started_at, 'failed', max_retries + 1)
        return AgentResult.fail(last_error or "Check failed after all retries", 'check', max_retries + 1)

    # =========================================================================
    # Top-level task pipeline
    # =========================================================================

    def _mark_phase_failed(self, task_id: str, result: AgentResult) -> bool:
        self.tasks[task_id].status = 'failed'
        self.tasks[task_id].error = result.error or f"Failed at phase: {result.phase_key}"
        self._save_task_status(task_id)
        return False

    async def process_task(self, task_id: str) -> bool:
        """Process a single candidate crash task through the complete pipeline."""
        self.logger.info(f"[{task_id}] Starting task processing")

        working_dir = self.android_tasks_dir / task_id
        working_dir.mkdir(parents=True, exist_ok=True)

        seed_file = self.task_seed_dir / f"{task_id}.md"
        if not seed_file.exists():
            self.logger.error(f"[{task_id}] Seed file not found: {seed_file}")
            return False
        seed_content = seed_file.read_text()

        self.tasks[task_id] = AndroidTaskStatus(
            task_id=task_id, status='in_progress', current_phase='initialization',
            started_at=datetime.now(), working_dir=working_dir,
        )

        try:
            # Phase 1-2: Miner, Generator
            for phase_key in ['miner', 'generator']:
                content = seed_content if phase_key == 'miner' else None
                self.tasks[task_id].current_phase = phase_key
                result = await self._run_agent(phase_key, task_id, working_dir, content)
                if not result.success:
                    return self._mark_phase_failed(task_id, result)

            # Phase 3: Builder (dual-version build with fix-retry loop)
            self.tasks[task_id].current_phase = 'build'
            result = await self._run_phase_build(task_id, working_dir)
            if not result.success:
                return self._mark_phase_failed(task_id, result)

            # Phase 4: Repro (local iteration -> Device Farm gate)
            self.tasks[task_id].current_phase = 'repro'
            result = await self._run_phase_repro(task_id, working_dir)
            if not result.success:
                return self._mark_phase_failed(task_id, result)

            # Phase 5: Curator (difficulty + coverage balancing)
            self.tasks[task_id].current_phase = 'curator'
            result = await self._run_agent('curator', task_id, working_dir)
            if not result.success:
                return self._mark_phase_failed(task_id, result)

            # Phase 6: Checker (final validation + leakage cleanup)
            self.tasks[task_id].current_phase = 'check'
            result = await self._run_phase_check(task_id, working_dir)
            if not result.success:
                return self._mark_phase_failed(task_id, result)

            self.tasks[task_id].status = 'completed'
            self.tasks[task_id].completed_at = datetime.now()
            self._save_task_status(task_id)
            self.logger.info(f"[{task_id}] Successfully completed all phases")
            return True

        except Exception as e:
            self.tasks[task_id].status = 'failed'
            self.tasks[task_id].error = str(e)
            self._save_task_status(task_id)
            self.logger.error(f"[{task_id}] Exception: {e}", exc_info=True)
            return False

        finally:
            try:
                await self._close_all_sessions_for_task(task_id)
            except BaseException as e:
                self.logger.debug(f"[{task_id}] Error closing sessions: {type(e).__name__}")

    async def process_multiple_tasks(self, task_ids: List[str]) -> Dict[str, bool]:
        """Process multiple tasks in parallel using a sliding window (max_concurrent_tasks)."""
        max_concurrent = self.config['orchestrator']['max_concurrent_tasks']
        self.logger.info(f"Processing {len(task_ids)} tasks (max concurrent: {max_concurrent})")

        task_semaphore = asyncio.Semaphore(max_concurrent)
        results: Dict[str, bool] = {}

        async def process_with_semaphore(task_id: str) -> tuple:
            async with task_semaphore:
                try:
                    result = await self.process_task(task_id)
                    return task_id, result
                except Exception as e:
                    self.logger.error(f"[{task_id}] Exception: {e}")
                    return task_id, False

        tasks = [process_with_semaphore(tid) for tid in task_ids]
        completed = await asyncio.gather(*tasks, return_exceptions=True)

        for item in completed:
            if isinstance(item, BaseException):
                self.logger.error(f"Unexpected gather exception: {type(item).__name__}: {item}")
            elif isinstance(item, tuple) and len(item) == 2:
                task_id, result = item
                results[task_id] = result

        return results

    def get_task_status(self, task_id: str) -> Optional[AndroidTaskStatus]:
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> Dict[str, AndroidTaskStatus]:
        return self.tasks.copy()
