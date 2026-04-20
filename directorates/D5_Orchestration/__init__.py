"""
D5 — Orchestration
=====================
Inter-Directorate task routing and dispatch.
"""

from directorates.D5_Orchestration.orchestrator import (
    Orchestrator,
    DispatchRecord,
    DispatchStatus,
)

__all__ = ["Orchestrator", "DispatchRecord", "DispatchStatus"]
