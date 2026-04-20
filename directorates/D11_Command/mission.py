"""
D11 — Strategic Command: Mission Data Models
================================================
Structured representations for missions, tasks, and execution plans.

A Mission is a Director-level objective decomposed into an ordered
sequence of Tasks. Each Task targets a specific Directorate and
carries the data needed for execution.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class MissionStatus(str, Enum):
    """Lifecycle status of a Mission."""
    PENDING = "PENDING"        # Created, not yet started
    PLANNING = "PLANNING"      # Being decomposed into tasks
    ACTIVE = "ACTIVE"          # Tasks are being executed
    PAUSED = "PAUSED"          # Halted by Director or D12 gate
    COMPLETED = "COMPLETED"    # All tasks succeeded
    FAILED = "FAILED"          # One or more critical tasks failed
    ABORTED = "ABORTED"        # Director manually aborted


class TaskStatus(str, Enum):
    """Lifecycle status of a single Task within a Mission."""
    PENDING = "PENDING"
    ASSIGNED = "ASSIGNED"      # Dispatched to a Directorate
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"        # Skipped due to dependency failure


class TaskPriority(str, Enum):
    """Task execution priority."""
    CRITICAL = "CRITICAL"      # Must succeed for mission to complete
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"


# ---------------------------------------------------------------------------
# Task Model
# ---------------------------------------------------------------------------


class Task(BaseModel):
    """A single executable unit within a Mission."""
    task_id: str = Field(default_factory=lambda: f"task_{uuid4().hex[:8]}")
    title: str
    description: str
    target_directorate: str  # Which Directorate executes this
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    depends_on: list[str] = Field(default_factory=list)  # task_ids this depends on
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] = Field(default_factory=dict)
    assigned_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None


# ---------------------------------------------------------------------------
# Mission Model
# ---------------------------------------------------------------------------


class Mission(BaseModel):
    """A Director-level objective with a structured task plan."""
    mission_id: str = Field(default_factory=lambda: f"mission_{uuid4().hex[:8]}")
    title: str
    objective: str  # High-level description of what to achieve
    status: MissionStatus = MissionStatus.PENDING
    tasks: list[Task] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result_summary: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)

    @property
    def progress(self) -> float:
        """Completion percentage (0.0 to 1.0)."""
        if not self.tasks:
            return 0.0
        done = sum(1 for t in self.tasks if t.status in (TaskStatus.COMPLETED, TaskStatus.SKIPPED))
        return done / len(self.tasks)

    @property
    def next_pending_tasks(self) -> list[Task]:
        """Return tasks that are PENDING and have all dependencies satisfied."""
        completed_ids = {t.task_id for t in self.tasks if t.status == TaskStatus.COMPLETED}
        ready = []
        for task in self.tasks:
            if task.status != TaskStatus.PENDING:
                continue
            if all(dep in completed_ids for dep in task.depends_on):
                ready.append(task)
        return ready

    @property
    def has_failed_critical(self) -> bool:
        """Check if any CRITICAL task has failed."""
        return any(
            t.status == TaskStatus.FAILED and t.priority == TaskPriority.CRITICAL
            for t in self.tasks
        )
