"""
File State Management System

Tracks the source and modification history of every tracked file in the
Android crash-reproduction pipeline. Enables precise feedback routing when
agents encounter issues with specific files.

Ported from CVE-Factory's file_state_manager.py; TRACKED_FILES/TRACKED_DIRS
retargeted to this pipeline's artifacts (task.yaml, build/, repro/).
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from .tool_controller import AgentType


@dataclass
class FileModification:
    """Represents a single file modification event"""
    agent: str
    time: str
    action: str  # 'created', 'modified', 'deleted'


@dataclass
class FileState:
    """Represents the complete state of a file"""
    source_agent: str
    last_edit_agent: str
    created_time: str
    last_edit_time: str
    modifications: List[FileModification]


class FileStateManager:
    """Manages file state tracking throughout the Android crash-repro pipeline."""

    def __init__(self, working_dir: Path):
        self.working_dir = Path(working_dir)
        self.state_dir = self.working_dir / ".agent_state"
        self.state_file = self.state_dir / "file_states.json"

        self.state_dir.mkdir(parents=True, exist_ok=True)

        self.file_states: Dict[str, FileState] = self._load_file_states()

    def _load_file_states(self) -> Dict[str, FileState]:
        if not self.state_file.exists():
            return {}

        try:
            with open(self.state_file, 'r') as f:
                data = json.load(f)

            states = {}
            for path, state_data in data.items():
                modifications = [
                    FileModification(**mod) for mod in state_data.get('modifications', [])
                ]

                states[path] = FileState(
                    source_agent=state_data['source_agent'],
                    last_edit_agent=state_data['last_edit_agent'],
                    created_time=state_data['created_time'],
                    last_edit_time=state_data['last_edit_time'],
                    modifications=modifications
                )

            return states
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Warning: Failed to load file states: {e}")
            return {}

    def _save_file_states(self) -> None:
        data = {}
        for path, state in self.file_states.items():
            data[path] = {
                'source_agent': state.source_agent,
                'last_edit_agent': state.last_edit_agent,
                'created_time': state.created_time,
                'last_edit_time': state.last_edit_time,
                'modifications': [
                    {'agent': mod.agent, 'time': mod.time, 'action': mod.action}
                    for mod in state.modifications
                ]
            }

        with open(self.state_file, 'w') as f:
            json.dump(data, f, indent=2)

    # Only track these key files/dirs (no full directory walk).
    # task.yaml / crash_signature.json / repro_script.py: Generator's contract with Repro/Curator.
    # build/*: Builder's dual-version APKs + manifest.
    # repro/*: Repro agent's iterating repro script + local/device-farm results.
    TRACKED_FILES = ['task.yaml']
    TRACKED_DIRS = ['build', 'repro']

    def _get_tracked_files(self) -> List[Path]:
        files = []
        for f in self.TRACKED_FILES:
            p = self.working_dir / f
            if p.exists():
                files.append(p)
        for d in self.TRACKED_DIRS:
            dir_path = self.working_dir / d
            if dir_path.is_dir():
                for item in dir_path.rglob('*'):
                    if item.is_file():
                        files.append(item)
        return files

    def update_file_states(self, agent_type: AgentType) -> List[str]:
        agent_name = agent_type.value
        modified_files = []

        for file_path_abs in self._get_tracked_files():
            file_path_rel = file_path_abs.relative_to(self.working_dir)
            file_path_str = str(file_path_rel)

            try:
                mtime = file_path_abs.stat().st_mtime
                mtime_str = datetime.fromtimestamp(mtime).isoformat()
            except OSError:
                continue

            if file_path_str not in self.file_states:
                modification = FileModification(agent=agent_name, time=mtime_str, action="created")

                self.file_states[file_path_str] = FileState(
                    source_agent=agent_name,
                    last_edit_agent=agent_name,
                    created_time=mtime_str,
                    last_edit_time=mtime_str,
                    modifications=[modification]
                )
                modified_files.append(file_path_str)

            else:
                existing_state = self.file_states[file_path_str]

                if mtime_str > existing_state.last_edit_time:
                    modification = FileModification(agent=agent_name, time=mtime_str, action="modified")

                    existing_state.last_edit_agent = agent_name
                    existing_state.last_edit_time = mtime_str
                    existing_state.modifications.append(modification)
                    modified_files.append(file_path_str)

        self._save_file_states()
        return modified_files

    def find_responsible_agent(self, file_name: str) -> Optional[AgentType]:
        if file_name in self.file_states:
            agent_name = self.file_states[file_name].source_agent
            try:
                return AgentType(agent_name)
            except ValueError:
                return None

        for path, state in self.file_states.items():
            if (file_name in path or
                    path.endswith(file_name) or
                    Path(path).name == file_name):
                try:
                    return AgentType(state.source_agent)
                except ValueError:
                    continue

        return None

    def get_file_history(self, file_name: str) -> Optional[FileState]:
        if file_name in self.file_states:
            return self.file_states[file_name]

        for path, state in self.file_states.items():
            if (file_name in path or
                    path.endswith(file_name) or
                    Path(path).name == file_name):
                return state

        return None

    def get_agent_files(self, agent_type: AgentType) -> List[str]:
        agent_name = agent_type.value
        return [
            path for path, state in self.file_states.items()
            if state.source_agent == agent_name
        ]

    def save_to_logs(self) -> Path:
        """Save a copy of file states to .logs/ for persistence across phases."""
        logs_dir = self.working_dir / ".logs"
        logs_dir.mkdir(parents=True, exist_ok=True)

        backup_file = logs_dir / "file_states.json"

        data = {}
        for path, state in self.file_states.items():
            data[path] = {
                'source_agent': state.source_agent,
                'last_edit_agent': state.last_edit_agent,
                'created_time': state.created_time,
                'last_edit_time': state.last_edit_time,
                'modifications': [
                    {'agent': mod.agent, 'time': mod.time, 'action': mod.action}
                    for mod in state.modifications
                ]
            }

        with open(backup_file, 'w') as f:
            json.dump(data, f, indent=2)

        return backup_file

    @classmethod
    def load_from_logs(cls, working_dir: Path) -> 'FileStateManager':
        instance = cls(working_dir)

        logs_backup = working_dir / ".logs" / "file_states.json"
        if logs_backup.exists():
            try:
                with open(logs_backup, 'r') as f:
                    data = json.load(f)

                for path, state_data in data.items():
                    modifications = [
                        FileModification(**mod) for mod in state_data.get('modifications', [])
                    ]

                    instance.file_states[path] = FileState(
                        source_agent=state_data['source_agent'],
                        last_edit_agent=state_data['last_edit_agent'],
                        created_time=state_data['created_time'],
                        last_edit_time=state_data['last_edit_time'],
                        modifications=modifications
                    )

                instance._save_file_states()

            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Failed to load file states from logs: {e}")

        return instance

    def export_summary(self) -> Dict[str, Any]:
        summary = {'total_files': len(self.file_states), 'agents': {}, 'files': {}}

        for path, state in self.file_states.items():
            agent = state.source_agent
            if agent not in summary['agents']:
                summary['agents'][agent] = {'created_files': 0, 'modified_files': 0}
            summary['agents'][agent]['created_files'] += 1

            for mod in state.modifications:
                if mod.action == 'modified' and mod.agent != agent:
                    if mod.agent not in summary['agents']:
                        summary['agents'][mod.agent] = {'created_files': 0, 'modified_files': 0}
                    summary['agents'][mod.agent]['modified_files'] += 1

        for path, state in self.file_states.items():
            summary['files'][path] = {
                'source_agent': state.source_agent,
                'last_edit_agent': state.last_edit_agent,
                'modifications_count': len(state.modifications)
            }

        return summary
