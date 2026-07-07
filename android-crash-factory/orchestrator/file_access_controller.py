"""
File Access Control for the Android Crash Factory Multi-Agent System

Controls which files and directories each agent can access. Implements the
"blind builder" pattern (Builder cannot see the repro/ directory, so it
cannot shape the build to make reproduction artificially easy) and other
per-agent scoping rules.

Ported from CVE-Factory's file_access_controller.py. Uses Claude Agent SDK's
PreToolUse hooks for enforcement (see CVE-Factory docs/architecture.md for
why hooks are used instead of the can_use_tool callback).
"""

from typing import List, Set, Dict, Any
from pathlib import Path
import fnmatch
import re
from .tool_controller import AgentType

from claude_agent_sdk.types import (
    HookMatcher,
    PreToolUseHookInput,
    HookContext,
)


class FileAccessController:
    """
    Controls file and directory access permissions for each agent.

    Key features:
    - Builder agent cannot see repro/ (blind building: it must build a
      faithful buggy/fixed APK pair without knowing how reproduction will
      be attempted, so it cannot inadvertently make crashes trivial or
      impossible to trigger).
    - Agents only write to their own .agent_state/*_output/ scratch space
      plus their designated pipeline artifacts.
    - Orchestrator enforces these restrictions at SDK level.
    """

    ACCESS_RULES: Dict[AgentType, Dict[str, List[str]]] = {
        AgentType.MINER: {
            'read_allowed': ['*'],
            'write_allowed': ['*'],
            'denied': ['.logs/*'],
        },

        AgentType.GENERATOR: {
            'read_allowed': ['*'],
            'write_allowed': ['*'],
            'denied': ['.logs/*'],
        },

        AgentType.BUILDER: {
            'read_allowed': ['*'],
            'write_allowed': ['*'],
            # Blind building: cannot see the repro script/signature (would reveal
            # exactly how the crash is expected to be triggered, and could be used
            # to shape the build to make that trigger trivial or impossible),
            # and cannot see the fix diff bundled for Generator/Curator reference.
            'denied': ['.logs/*', 'repro/*', 'task-deps/*fix*', 'task-deps/*.patch'],
        },

        AgentType.REPRO: {
            'read_allowed': ['*'],
            'write_allowed': ['*'],
            'denied': ['.logs/*'],
        },

        AgentType.CURATOR: {
            'read_allowed': ['*'],  # Needs full read access to score/balance the task
            'write_allowed': ['.agent_state/curator_output/*', '.agent_state/curator-res.xml'],
            'denied': [],
        },

        AgentType.CHECKER: {
            'read_allowed': ['*'],  # Final gate, needs full read access including .logs/
            'write_allowed': ['*'],
            'denied': [],
        },
    }

    @classmethod
    def can_read_file(cls, agent_type: AgentType, file_path: str) -> bool:
        rules = cls.ACCESS_RULES.get(agent_type, {})
        read_allowed = rules.get('read_allowed', [])
        denied_patterns = rules.get('denied', [])

        norm_path = str(Path(file_path))
        norm_path_lower = norm_path.lower()

        for pattern in denied_patterns:
            if fnmatch.fnmatch(norm_path_lower, pattern.lower()):
                return False

        for pattern in read_allowed:
            if fnmatch.fnmatch(norm_path, pattern):
                return True

        return False

    @classmethod
    def can_write_file(cls, agent_type: AgentType, file_path: str) -> bool:
        rules = cls.ACCESS_RULES.get(agent_type, {})
        write_allowed = rules.get('write_allowed', [])
        denied_patterns = rules.get('denied', [])

        norm_path = str(Path(file_path))
        norm_path_lower = norm_path.lower()

        for pattern in denied_patterns:
            if fnmatch.fnmatch(norm_path_lower, pattern.lower()):
                return False

        for pattern in write_allowed:
            if fnmatch.fnmatch(norm_path, pattern):
                return True

        return False

    @classmethod
    def can_access_file(cls, agent_type: AgentType, file_path: str) -> bool:
        """Legacy alias for can_read_file."""
        return cls.can_read_file(agent_type, file_path)

    @classmethod
    def get_accessible_files(cls, agent_type: AgentType, all_files: List[str]) -> List[str]:
        return [f for f in all_files if cls.can_read_file(agent_type, f)]

    @classmethod
    def get_writable_files(cls, agent_type: AgentType, all_files: List[str]) -> List[str]:
        return [f for f in all_files if cls.can_write_file(agent_type, f)]

    @classmethod
    def get_hidden_directories(cls, agent_type: AgentType) -> Set[str]:
        rules = cls.ACCESS_RULES.get(agent_type, {})
        denied_patterns = rules.get('denied', [])

        dirs = set()
        for pattern in denied_patterns:
            if pattern.endswith('/*'):
                dirs.add(pattern[:-2])
            elif '/' in pattern and not pattern.endswith('*'):
                dirs.add(str(Path(pattern).parent))

        return dirs

    @classmethod
    def get_visible_file_tree(cls, agent_type: AgentType, base_path: Path) -> Dict:
        tree = {}

        if not base_path.exists():
            return tree

        for item in base_path.rglob('*'):
            rel_path = str(item.relative_to(base_path))
            if cls.can_read_file(agent_type, rel_path):
                parts = Path(rel_path).parts
                current = tree
                for part in parts[:-1]:
                    current = current.setdefault(part, {})
                if item.is_file():
                    current[parts[-1]] = 'FILE'
                else:
                    current.setdefault(parts[-1], {})

        return tree


def check_builder_blind_repro(working_dir: Path) -> Dict[str, bool]:
    """
    Verify that Builder agent correctly implements blind building
    with respect to the repro/ directory.
    """
    results = {
        'repro_dir_exists': (working_dir / 'repro').exists(),
        'builder_can_read_repro': FileAccessController.can_read_file(
            AgentType.BUILDER, 'repro/repro_script.py'
        ),
        'builder_can_write_repro': FileAccessController.can_write_file(
            AgentType.BUILDER, 'repro/repro_script.py'
        ),
        'repro_can_read_repro': FileAccessController.can_read_file(
            AgentType.REPRO, 'repro/repro_script.py'
        ),
        'repro_can_write_repro': FileAccessController.can_write_file(
            AgentType.REPRO, 'repro/repro_script.py'
        ),
    }

    results['blind_building_ok'] = (
        not results['builder_can_read_repro'] and
        not results['builder_can_write_repro'] and
        results['repro_can_read_repro'] and
        results['repro_can_write_repro']
    )

    return results


def _get_denial_reason(agent_type: AgentType, file_path: str, operation: str = "access") -> str:
    if file_path.startswith('.logs'):
        return "'.logs/' directory is reserved for orchestrator logs"

    if agent_type == AgentType.BUILDER:
        if file_path.startswith('repro'):
            return (
                f"To prevent shaping the build around the expected trigger, you are not "
                f"allowed to view '{file_path}'. Build the environment based only on "
                f"public.md, for_builder.md and docker_requirements.md."
            )
        if file_path.startswith('task-deps/'):
            return (
                f"To prevent data leakage/mock, you are not allowed to view '{file_path}'. "
                f"This file contains fix/patch information that must not influence your build."
            )

    return f"Cannot {operation} '{file_path}'"


def create_file_access_hooks(
    agent_type: AgentType,
    working_dir: Path
) -> Dict[str, List[HookMatcher]]:
    """
    Create PreToolUse hooks for file access control.

    Ported from CVE-Factory's create_file_access_hooks(). Hooks are used
    instead of the can_use_tool callback due to known SDK bugs in streaming
    mode (see CVE-Factory GitHub issues #227, #200 referenced in its docs).
    """
    import logging
    from .tool_controller import ToolController, CommandFilter

    logger = logging.getLogger(__name__)

    task_id = working_dir.name

    READ_TOOLS = {'Read': 'file_path', 'Glob': 'path', 'Grep': 'path'}
    WRITE_TOOLS = {'Write': 'file_path', 'Edit': 'file_path'}

    GLOBAL_BLOCKED_PATHS = ['/tmp', '/var/tmp', '/home', '/root', '/etc', '/usr', '/var']

    # Structure: project_root/android_tasks/<task_id>/ -> working_dir
    # Allow READ access to project_root/scripts/ for check scripts.
    project_root = working_dir.parent.parent
    scripts_dir = str((project_root / 'scripts').resolve())
    ALLOWED_READ_DIRS = [scripts_dir]

    def _deny_response(hook_event_name: str, reason: str) -> Dict[str, Any]:
        return {
            'hookSpecificOutput': {
                'hookEventName': hook_event_name,
                'permissionDecision': 'deny',
                'permissionDecisionReason': reason,
            }
        }

    def _allow_response(hook_event_name: str) -> Dict[str, Any]:
        return {
            'hookSpecificOutput': {
                'hookEventName': hook_event_name,
                'permissionDecision': 'allow',
            }
        }

    async def pre_tool_use_hook(
        input_data: PreToolUseHookInput,
        tool_use_id: str,
        context: HookContext
    ) -> Dict[str, Any]:
        tool_name = input_data.get('tool_name', '')
        tool_input = input_data.get('tool_input', {})
        hook_event_name = input_data.get('hook_event_name', 'PreToolUse')

        if not ToolController.is_tool_allowed(agent_type, tool_name):
            logger.warning(f"[FILE_ACCESS_HOOK] {task_id} | {agent_type.value} | DENIED: tool {tool_name} not allowed")
            return _deny_response(hook_event_name, f"Tool '{tool_name}' is not allowed for {agent_type.value}")

        if tool_name == 'Bash':
            command = tool_input.get('command', '')

            is_dangerous, reason = CommandFilter.is_dangerous(command)
            if is_dangerous:
                logger.warning(f"[FILE_ACCESS_HOOK] {task_id} | {agent_type.value} | BLOCKED: dangerous cmd - {reason}")
                return _deny_response(hook_event_name, f"Dangerous command blocked: {reason}")

            is_docker_command = bool(re.search(r'\bdocker\s+(exec|run)\b', command))
            if not is_docker_command:
                for blocked_path in GLOBAL_BLOCKED_PATHS:
                    escaped_path = re.escape(blocked_path)
                    write_patterns = [
                        rf'>\s*{escaped_path}/', rf'>>\s*{escaped_path}/',
                        rf'\btee\b.*{escaped_path}/', rf'\bcp\b.*\s+{escaped_path}/',
                        rf'\bmv\b.*\s+{escaped_path}/', rf'\btouch\b.*{escaped_path}/',
                        rf'\bmkdir\b.*{escaped_path}/', rf'\bgit\s+clone\b.*{escaped_path}/',
                        rf'\bcd\s+{escaped_path}[/\s]',
                    ]
                    for pattern in write_patterns:
                        if re.search(pattern, command, re.IGNORECASE):
                            logger.warning(f"[FILE_ACCESS_HOOK] {task_id} | {agent_type.value} | BLOCKED: write to system path {blocked_path}")
                            return _deny_response(hook_event_name, f"Cannot write to system path '{blocked_path}'. Use task working directory.")

            return _allow_response(hook_event_name)

        is_read = tool_name in READ_TOOLS
        is_write = tool_name in WRITE_TOOLS

        if not is_read and not is_write:
            return _allow_response(hook_event_name)

        path_param = READ_TOOLS.get(tool_name) or WRITE_TOOLS.get(tool_name)
        file_path = tool_input.get(path_param)

        if not file_path:
            return _allow_response(hook_event_name)

        working_dir_resolved = str(working_dir.resolve())
        try:
            path_obj = Path(file_path)
            if path_obj.is_absolute():
                abs_path_str = str(path_obj.resolve())
            else:
                abs_path = (working_dir / file_path).resolve()
                abs_path_str = str(abs_path)

            is_in_working_dir = abs_path_str.startswith(working_dir_resolved + '/') or abs_path_str == working_dir_resolved

            is_in_allowed_read_dir = False
            if is_read:
                for allowed_dir in ALLOWED_READ_DIRS:
                    if abs_path_str.startswith(allowed_dir + '/') or abs_path_str == allowed_dir:
                        is_in_allowed_read_dir = True
                        break

            if not is_in_working_dir and not is_in_allowed_read_dir:
                logger.warning(f"[FILE_ACCESS_HOOK] {task_id} | {agent_type.value} | DENIED: path outside working dir: {file_path}")
                return _deny_response(hook_event_name, f"Cannot access files outside task working directory: {file_path}")

            if is_in_allowed_read_dir:
                return _allow_response(hook_event_name)

            if path_obj.is_absolute():
                rel_path = abs_path_str[len(working_dir_resolved):].lstrip('/')
            else:
                rel_path = file_path
        except Exception as e:
            logger.warning(f"[FILE_ACCESS_HOOK] {task_id} | {agent_type.value} | ERROR: path validation - {e}")
            return _deny_response(hook_event_name, f"Invalid path: {file_path}")

        if is_read:
            allowed = FileAccessController.can_read_file(agent_type, rel_path)
            operation = "read"
        else:
            allowed = FileAccessController.can_write_file(agent_type, rel_path)
            operation = "write"

        if allowed:
            return _allow_response(hook_event_name)
        else:
            reason = _get_denial_reason(agent_type, rel_path, operation)
            logger.warning(f"[FILE_ACCESS_HOOK] {task_id} | {agent_type.value} | DENIED: {operation} {rel_path} - {reason}")
            return _deny_response(hook_event_name, f"Access denied: {reason}")

    return {
        'PreToolUse': [
            HookMatcher(
                matcher=None,
                hooks=[pre_tool_use_hook],
            )
        ]
    }
