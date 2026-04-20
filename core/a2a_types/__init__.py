"""
A2A Type Definitions — Shared Pydantic Schemas
================================================
All inter-Directorate communication uses these canonical types.
Structured text templates → external parser → validated objects.
"""

from core.a2a_types.messages import (
    AgentMessage,
    DirectorateID,
    MessagePriority,
    TaskAssignment,
    TaskResult,
)
from core.a2a_types.exceptions import (
    AsyncException,
    ExceptionSeverity,
)

__all__ = [
    "AgentMessage",
    "AsyncException",
    "DirectorateID",
    "ExceptionSeverity",
    "MessagePriority",
    "TaskAssignment",
    "TaskResult",
]
