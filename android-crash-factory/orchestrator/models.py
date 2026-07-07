"""
Data Models for the Android Crash Factory Multi-Agent System

Ported from CVE-Factory's models.py: cve_id -> task_id, CVE-specific phases
replaced with the Mine -> Generate -> Build -> Repro -> Curate -> Check pipeline.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime

from .tool_controller import AgentType
from .feedback_processor import FeedbackIssue


# =============================================================================
# Result Types
# =============================================================================

@dataclass
class AgentResult:
    """Result of an agent execution."""
    success: bool
    error: Optional[str] = None
    phase_key: Optional[str] = None
    attempts: int = 1
    missing_files: List[str] = field(default_factory=list)

    @staticmethod
    def ok(phase_key: str = None, attempts: int = 1) -> 'AgentResult':
        return AgentResult(success=True, phase_key=phase_key, attempts=attempts)

    @staticmethod
    def fail(error: str, phase_key: str = None, attempts: int = 1, missing_files: List[str] = None) -> 'AgentResult':
        return AgentResult(success=False, error=error, phase_key=phase_key, attempts=attempts, missing_files=missing_files or [])


# =============================================================================
# Phase Definitions
# =============================================================================

@dataclass
class PhaseDefinition:
    """Definition for an agent phase - structural data only.

    Note: max_retries comes from config.yaml's orchestrator.max_retries,
    not from this definition. This keeps tunable parameters in config.yaml.
    """
    agent_type: AgentType
    phase_num: int
    phase_name: str
    output_dirs: List[str] = field(default_factory=list)
    required_files: List[str] = field(default_factory=list)
    needs_task_content: bool = False


# Phase definitions for all agent phases.
# Tunable parameters (timeouts, retries, limits) live in config.yaml.
PHASE_DEFINITIONS: Dict[str, PhaseDefinition] = {
    'miner': PhaseDefinition(
        agent_type=AgentType.MINER,
        phase_num=1,
        phase_name="Miner - Candidate Research & Triage",
        output_dirs=['.agent_state/miner_output'],
        required_files=[
            '.agent_state/miner-res.xml',
            '.agent_state/miner_output/public.md',
            '.agent_state/miner_output/for_generator.md',
            '.agent_state/miner_output/for_builder.md',
            '.agent_state/miner_output/for_repro.md',
        ],
        needs_task_content=True,
    ),
    'generator': PhaseDefinition(
        agent_type=AgentType.GENERATOR,
        phase_num=2,
        phase_name="Generator - Task, Signature & Repro Template Creation",
        output_dirs=['.agent_state/generator_output', 'repro'],
        required_files=[
            '.agent_state/generator-res.xml',
            'task.yaml',
            'repro/crash_signature.json',
            'repro/repro_script.py',
        ],
        needs_task_content=False,
    ),
    'builder': PhaseDefinition(
        agent_type=AgentType.BUILDER,
        phase_num=3,
        phase_name="Builder - Dual-Version APK Construction",
        output_dirs=['.agent_state/builder_output', 'build'],
        required_files=[
            '.agent_state/builder-res.xml',
            'build/buggy.apk',
            'build/fixed.apk',
            'build/build_manifest.json',
        ],
        needs_task_content=False,
    ),
    'repro': PhaseDefinition(
        agent_type=AgentType.REPRO,
        phase_num=4,
        phase_name="Repro - Local Iteration & Device Farm Confirmation",
        output_dirs=['.agent_state/repro_output'],
        required_files=['.agent_state/repro-res.xml'],
        needs_task_content=False,
    ),
    'curator': PhaseDefinition(
        agent_type=AgentType.CURATOR,
        phase_num=5,
        phase_name="Curator - Difficulty Scoring & Coverage Balancing",
        output_dirs=['.agent_state/curator_output'],
        required_files=[
            '.agent_state/curator-res.xml',
            '.agent_state/curator_output/difficulty.json',
        ],
        needs_task_content=False,
    ),
    'checker': PhaseDefinition(
        agent_type=AgentType.CHECKER,
        phase_num=6,
        phase_name="Checker - Final Validation & Leakage Cleanup",
        output_dirs=['.agent_state/checker_output'],
        required_files=[
            '.agent_state/checker-res.xml',
            'final_report.md',
        ],
        needs_task_content=False,
    ),
}


# =============================================================================
# Phase Records and Task Status
# =============================================================================

@dataclass
class PhaseRecord:
    """Record of a single phase execution"""
    name: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    attempts: int = 1
    status: str = 'completed'  # 'completed', 'failed'
    feedbacks: List[FeedbackIssue] = None  # Parsed from {agent}-res.xml

    def __post_init__(self):
        if self.feedbacks is None:
            self.feedbacks = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'started_at': self.started_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'attempts': self.attempts,
            'status': self.status,
            'feedbacks': [{'name': f.name, 'reason': f.reason} for f in self.feedbacks]
        }


@dataclass
class AndroidTaskStatus:
    """Status of an Android crash-reproduction task."""
    task_id: str
    status: str  # 'pending', 'in_progress', 'completed', 'failed'
    current_phase: str
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    phases_completed: List[PhaseRecord] = None
    working_dir: Optional[Path] = None  # For saving to .logs/

    def __post_init__(self):
        if self.phases_completed is None:
            self.phases_completed = []

    def add_phase(self, name: str, started_at: datetime, completed_at: datetime = None,
                  attempts: int = 1, status: str = 'completed',
                  feedbacks: List[FeedbackIssue] = None) -> None:
        self.phases_completed.append(PhaseRecord(
            name=name,
            started_at=started_at,
            completed_at=completed_at or datetime.now(),
            attempts=attempts,
            status=status,
            feedbacks=feedbacks or []
        ))
        if self.working_dir:
            logs_dir = self.working_dir / ".logs"
            logs_dir.mkdir(parents=True, exist_ok=True)
            with open(logs_dir / "task_status.json", 'w') as f:
                json.dump(self.to_dict(), f, indent=2)

    def get_phase_names(self) -> List[str]:
        return [p.name for p in self.phases_completed]

    def to_dict(self) -> Dict[str, Any]:
        return {
            'task_id': self.task_id,
            'status': self.status,
            'current_phase': self.current_phase,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'error': self.error,
            'phases_completed': [p.to_dict() for p in self.phases_completed]
        }

    @classmethod
    def load_from_logs(cls, working_dir: Path) -> Optional['AndroidTaskStatus']:
        status_file = working_dir / ".logs" / "task_status.json"
        if not status_file.exists():
            return None

        try:
            with open(status_file, 'r') as f:
                data = json.load(f)

            phases = []
            for p in data.get('phases_completed', []):
                feedbacks = [FeedbackIssue(**fb) for fb in p.get('feedbacks', [])]
                phases.append(PhaseRecord(
                    name=p['name'],
                    started_at=datetime.fromisoformat(p['started_at']),
                    completed_at=datetime.fromisoformat(p['completed_at']) if p.get('completed_at') else None,
                    attempts=p.get('attempts', 1),
                    status=p.get('status', 'completed'),
                    feedbacks=feedbacks
                ))

            return cls(
                task_id=data['task_id'],
                status=data['status'],
                current_phase=data['current_phase'],
                started_at=datetime.fromisoformat(data['started_at']) if data.get('started_at') else None,
                completed_at=datetime.fromisoformat(data['completed_at']) if data.get('completed_at') else None,
                error=data.get('error'),
                phases_completed=phases,
                working_dir=working_dir
            )
        except Exception as e:
            logging.getLogger(__name__).warning(f"Failed to load task status from {status_file}: {e}")
            return None
