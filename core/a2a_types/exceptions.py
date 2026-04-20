"""
A2A Protocol — Exception Types
================================
Defines the canonical schema for ASYNC_EXCEPTION payloads.
These types are used by the exceptions_channel module and
are immutable to D13.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from core.a2a_types.messages import DirectorateID


class ExceptionSeverity(str, Enum):
    """
    Severity levels as defined in the Blueprint.
    WARNING  → Notify Director. System continues.
    PAUSE    → Halt specific action. Await Director approval (D12 gate).
    HALT     → Full or branch halt. Await Director instruction.
    """
    WARNING = "WARNING"
    PAUSE = "PAUSE"
    HALT = "HALT"


class AsyncException(BaseModel):
    """
    Canonical payload for the ASYNC_EXCEPTION channel.
    This is the ONLY outbound communication during Dark Mode operation.

    Triggers (from Blueprint):
      - Budget ≥ 80%  → WARNING
      - Budget = 100%  → HALT
      - Legal/jurisdiction conflict  → HALT
      - D6 unrecoverable failure (>N retries)  → HALT
      - D12 gate triggered  → PAUSE
      - D13 attempts kill switch write  → HALT
    """
    exception_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    severity: ExceptionSeverity
    source_directorate: DirectorateID
    trigger: str = Field(
        ...,
        description="Human-readable trigger condition (e.g., 'Budget ≥ 80% of cap')."
    )
    action_taken: str = Field(
        ...,
        description="What the system did in response (e.g., 'Auto-halt. Awaiting instruction.')."
    )
    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Snapshot of relevant system state at the time of the exception."
    )
    mission_id: UUID | None = None
    affected_branch: str | None = Field(
        default=None,
        description="Identifies the specific execution branch that was halted, if applicable."
    )
    requires_director_action: bool = Field(
        default=True,
        description="If True, the system is blocked until the Director responds."
    )

    class Config:
        frozen = True  # Exception payloads are immutable once emitted
