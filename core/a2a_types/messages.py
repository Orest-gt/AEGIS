"""
A2A Protocol — Message Types
==============================
Canonical message schemas for Agent-to-Agent communication.
All Directorates send and receive these types exclusively.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class DirectorateID(str, Enum):
    """All 13 Directorates of Project AEGIS."""
    D1_COLLECTION = "D1"
    D2_VALIDATION = "D2"
    D3_ANALYSIS = "D3"
    D4_KNOWLEDGE = "D4"
    D5_ORCHESTRATION = "D5"
    D6_SUPERVISION = "D6"
    D7_COMMUNICATION = "D7"
    D8_DISSEMINATION = "D8"
    D9_COUNTERINTEL = "D9"
    D10_RESOURCE = "D10"
    D11_COMMAND = "D11"
    D12_HITL = "D12"
    D13_RDE = "D13"


class MessagePriority(str, Enum):
    """Priority levels for inter-agent messages."""
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"  # Triggers immediate processing


class AgentMessage(BaseModel):
    """
    Canonical message envelope for all A2A communications.
    Every message is signed with the sender's Directorate ID
    and carries full provenance metadata.
    """
    message_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sender: DirectorateID
    recipient: DirectorateID
    priority: MessagePriority = MessagePriority.NORMAL
    subject: str = Field(..., max_length=256)
    payload: dict[str, Any] = Field(default_factory=dict)
    correlation_id: UUID | None = Field(
        default=None,
        description="Links related messages across a multi-step task."
    )

    class Config:
        frozen = True  # Messages are immutable once created


class TaskAssignment(BaseModel):
    """
    A task dispatched by D5 (Orchestration) or D11 (Command) to a
    target Directorate. Contains the objective, constraints, and
    a reference to the originating mission.
    """
    task_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    assigned_by: DirectorateID
    assigned_to: DirectorateID
    mission_id: str
    objective: str
    constraints: dict[str, Any] = Field(default_factory=dict)
    deadline_seconds: float | None = None
    priority: MessagePriority = MessagePriority.NORMAL
    input_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Data injected by D5 from upstream task outputs (Blueprint Rule 3: provenance chain)."
    )


class TaskResult(BaseModel):
    """
    Result returned by a Directorate after completing (or failing)
    a TaskAssignment. Carries provenance chain for D4 ingestion.
    """
    result_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    task_id: UUID  # References the original TaskAssignment
    source: DirectorateID
    success: bool
    output: dict[str, Any] = Field(default_factory=dict)
    error_detail: str | None = None
    confidence: float = Field(
        default=1.0, ge=0.0, le=1.0,
        description="Agent-self-assessed confidence in this result (Rule 5: edge weight factor)."
    )
