"""
Tool Access Control for the Android Crash Factory Multi-Agent System

Defines which tools each agent CANNOT access (denylist approach) and which
bash commands are forbidden. Ported from CVE-Factory's tool_controller.py,
adapted for Gradle/adb/emulator/Device-Farm command surfaces instead of
Docker/CVE surfaces.
"""

import re
from typing import List, Dict, Set, Tuple
from enum import Enum


# Dangerous bash command patterns that should NEVER be executed
DANGEROUS_COMMAND_PATTERNS: List[Tuple[str, str]] = [
    # Docker commands that affect ALL containers (still used for local build/emulator host)
    (r'docker\s+rm\s+.*\$\(docker\s+ps', 'Bulk container removal'),
    (r'docker\s+stop\s+.*\$\(docker\s+ps', 'Bulk container stop'),
    (r'docker\s+kill\s+.*\$\(docker\s+ps', 'Bulk container kill'),
    (r'docker\s+container\s+prune', 'Container prune'),
    (r'docker\s+system\s+prune', 'System prune'),
    (r'docker\s+image\s+prune\s+-a', 'Remove all images'),
    (r'docker\s+volume\s+prune', 'Volume prune'),
    (r'docker\s+network\s+prune', 'Network prune'),

    # adb/emulator commands that affect ALL devices, not just this task's AVD
    (r'adb\s+devices\s*-l\s*\|.*xargs.*adb\s+.*-s', 'Bulk adb operation across all devices'),
    (r'adb\s+kill-server', 'Kills the shared adb server, affecting all concurrent tasks'),
    (r'emulator\s+.*-wipe-data.*-avd\s+(?!crash_factory)', 'Wiping an AVD outside this task scope'),
    (r'avdmanager\s+delete\s+avd\s+.*--name\s+(?!crash_factory)', 'Deleting an AVD outside this task scope'),

    # Dangerous system commands (only match truly dangerous patterns)
    (r'rm\s+(-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*|-[a-zA-Z]*f[a-zA-Z]*r[a-zA-Z]*)\s+/\s*$', 'Remove root filesystem'),
    (r'rm\s+(-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*|-[a-zA-Z]*f[a-zA-Z]*r[a-zA-Z]*)\s+/\s*[;&|]', 'Remove root filesystem'),
    (r'rm\s+(-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*|-[a-zA-Z]*f[a-zA-Z]*r[a-zA-Z]*)\s+/\*', 'Remove all files'),
    (r'rm\s+-rf\s+~', 'Remove home directory'),
    (r'mkfs\.', 'Format filesystem'),
    (r'dd\s+if=.*of=/dev/', 'Write to device'),
    (r'>\s*/dev/sd', 'Overwrite disk'),

    # Fork bombs and resource exhaustion
    (r':\(\)\s*\{\s*:\|:&\s*\};:', 'Fork bomb'),
    (r'while\s+true.*done', 'Infinite loop (use with caution)'),

    # Cloud Device Farm cost-blast-radius guards
    (r'aws\s+devicefarm\s+delete-project', 'Deleting a Device Farm project'),
    (r'gcloud\s+firebase\s+test\s+android\s+.*--num-flaky-test-attempts\s+[1-9][0-9]+', 'Excessive Firebase Test Lab retry count'),
]


class AgentType(Enum):
    """Enumeration of agent types in the Android Crash Factory pipeline."""
    MINER = "miner"
    GENERATOR = "generator"
    BUILDER = "builder"
    REPRO = "repro"
    CURATOR = "curator"
    CHECKER = "checker"


class ToolController:
    """
    Controls tool access permissions for each agent type using a denylist approach.

    Instead of specifying which tools each agent CAN use (allowlist), we specify
    which tools each agent CANNOT use (denylist). Most agents have full access;
    only a few need specific restrictions.
    """

    DISALLOWED_TOOLS: Dict[AgentType, Set[str]] = {
        # Builder/Repro/Curator/Checker: no web access (they work from mined/generated
        # materials only, not live internet research)
        AgentType.BUILDER: {'WebSearch', 'WebFetch'},
        AgentType.REPRO: {'WebSearch', 'WebFetch'},
        AgentType.GENERATOR: {'WebSearch', 'WebFetch'},
        AgentType.CHECKER: {'WebSearch', 'WebFetch'},
        # Curator: read-only audit/balancing decision, no Edit and no web access
        AgentType.CURATOR: {'Edit', 'WebSearch', 'WebFetch'},
        # Miner: no restrictions (full access including web, needed for issue mining)
    }

    @classmethod
    def get_disallowed_tools(cls, agent_type: AgentType) -> List[str]:
        denied = cls.DISALLOWED_TOOLS.get(agent_type, set())
        return sorted(list(denied))

    @classmethod
    def is_tool_allowed(cls, agent_type: AgentType, tool_name: str) -> bool:
        denied = cls.DISALLOWED_TOOLS.get(agent_type, set())
        return tool_name not in denied

    @classmethod
    def get_tool_restrictions_summary(cls, agent_type: AgentType) -> str:
        denied = cls.get_disallowed_tools(agent_type)
        if not denied:
            return f"{agent_type.value}: no restrictions"
        return f"{agent_type.value}: denied [{', '.join(denied)}]"

    @classmethod
    def get_all_tool_configs(cls) -> Dict[str, List[str]]:
        return {
            agent_type.value: cls.get_disallowed_tools(agent_type)
            for agent_type in AgentType
        }


def get_agent_disallowed_tools(agent_name: str) -> List[str]:
    try:
        agent_type = AgentType(agent_name.lower())
        return ToolController.get_disallowed_tools(agent_type)
    except ValueError:
        raise ValueError(f"Unknown agent type: {agent_name}")


class CommandFilter:
    """Filters dangerous bash commands to prevent destructive operations."""

    @classmethod
    def is_dangerous(cls, command: str) -> Tuple[bool, str]:
        for pattern, reason in DANGEROUS_COMMAND_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                return True, reason
        return False, ""

    @classmethod
    def validate_command(cls, command: str) -> str:
        is_dangerous, reason = cls.is_dangerous(command)
        if is_dangerous:
            raise ValueError(f"Dangerous command blocked: {reason}")
        return command

    @classmethod
    def get_blocked_patterns(cls) -> List[str]:
        return [f"{reason}: {pattern}" for pattern, reason in DANGEROUS_COMMAND_PATTERNS]


def is_command_safe(command: str) -> Tuple[bool, str]:
    is_dangerous, reason = CommandFilter.is_dangerous(command)
    return not is_dangerous, reason


if __name__ == "__main__":
    print("Agent Tool Restrictions (Denylist)\n" + "=" * 50)
    for agent_type in AgentType:
        denied = ToolController.get_disallowed_tools(agent_type)
        if denied:
            print(f"\n{agent_type.value.upper()}: denied")
            for tool in denied:
                print(f"  - {tool}")
        else:
            print(f"\n{agent_type.value.upper()}: no restrictions")

    print("\n\nBlocked Command Patterns\n" + "=" * 50)
    for pattern, reason in DANGEROUS_COMMAND_PATTERNS:
        print(f"  - {reason}")
