"""
AEGIS API — D5 Orchestration Router
=======================================
Director-facing endpoints for task routing:
  - GET: Orchestrator summary, dispatch records, A2A message log
  - POST: Dispatch tasks, register directorates, report results
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.deps import get_exception_channel, get_kill_switch

logger = logging.getLogger("aegis.api.routers.d5")

router = APIRouter(prefix="/d5", tags=["D5 Orchestration"])

# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_orchestrator = None


def _get_orchestrator():
    """Return the singleton Orchestrator, lazy-initialized."""
    global _orchestrator
    if _orchestrator is None:
        from directorates.D5_Orchestration.orchestrator import Orchestrator
        _orchestrator = Orchestrator(
            kill_switch=get_kill_switch(),
            exception_channel=get_exception_channel(),
        )
    return _orchestrator


# ---------------------------------------------------------------------------
# GET — Summary
# ---------------------------------------------------------------------------

@router.get("/summary", summary="Get D5 orchestration summary")
async def get_summary() -> dict[str, Any]:
    """Returns registered directorates, dispatch counts, and message log size."""
    return _get_orchestrator().get_summary()


# ---------------------------------------------------------------------------
# GET — Dispatches
# ---------------------------------------------------------------------------

@router.get("/dispatches", summary="List dispatch records")
async def get_dispatches(
    mission_id: str | None = None,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List dispatched tasks, optionally filtered by mission or status."""
    from directorates.D5_Orchestration.orchestrator import DispatchStatus as DS
    s = DS(status) if status else None
    return _get_orchestrator().get_dispatches(mission_id=mission_id, status=s, limit=limit)


@router.get("/dispatches/{dispatch_id}", summary="Get dispatch details")
async def get_dispatch(dispatch_id: str) -> dict[str, Any]:
    """Get details of a specific dispatch."""
    result = _get_orchestrator().get_dispatch(dispatch_id)
    if result is None:
        return {"error": f"Dispatch '{dispatch_id}' not found."}
    return result


# ---------------------------------------------------------------------------
# GET — Message log
# ---------------------------------------------------------------------------

@router.get("/messages", summary="View A2A message log")
async def get_messages(limit: int = 50) -> list[dict[str, Any]]:
    """Returns the most recent A2A messages routed through D5."""
    return _get_orchestrator().get_message_log(limit=limit)


# ---------------------------------------------------------------------------
# POST — Register directorate
# ---------------------------------------------------------------------------

class RegisterDirectorateRequest(BaseModel):
    directorate_id: str


@router.post("/register", summary="Register a directorate with D5")
async def register_directorate(req: RegisterDirectorateRequest) -> dict[str, Any]:
    """Register a Directorate for task routing. No handler attached (queued mode)."""
    _get_orchestrator().register_directorate(req.directorate_id)
    return {"registered": True, "directorate_id": req.directorate_id}

# ---------------------------------------------------------------------------
# POST — Bootstrap Phase 2
# ---------------------------------------------------------------------------

@router.post("/bootstrap-phase2", summary="Bootstrap Phase 2 Local Directorates")
async def bootstrap_phase2() -> dict[str, Any]:
    """Dynamically load and register D1-D4, D7-D9, D12 to D5 Orchestrator."""
    from core.bootstrap import bootstrap_phase2_directorates
    registered = bootstrap_phase2_directorates(_get_orchestrator())
    return {"bootstrapped": True, "registered_count": len(registered), "directorates": registered}


# ---------------------------------------------------------------------------
# POST — Dispatch task
# ---------------------------------------------------------------------------

class DispatchTaskRequest(BaseModel):
    mission_id: str
    task_id: str
    target_directorate: str
    objective: str
    priority: str = "NORMAL"
    constraints: dict[str, Any] = Field(default_factory=dict)


@router.post("/dispatch", summary="Dispatch a task to a directorate")
async def dispatch_task(req: DispatchTaskRequest) -> dict[str, Any]:
    """Dispatch a task to a target Directorate via A2A protocol."""
    return _get_orchestrator().dispatch_task(
        mission_id=req.mission_id,
        task_id=req.task_id,
        target_directorate=req.target_directorate,
        objective=req.objective,
        priority=req.priority,
        constraints=req.constraints,
    )


# ---------------------------------------------------------------------------
# POST — Report result
# ---------------------------------------------------------------------------

class ReportResultRequest(BaseModel):
    dispatch_id: str
    success: bool
    output: dict[str, Any] | None = None
    error: str | None = None
    confidence: float = 1.0


@router.post("/result", summary="Report a task result")
async def report_result(req: ReportResultRequest) -> dict[str, Any]:
    """Report a TaskResult for a dispatched task."""
    return _get_orchestrator().report_result(
        dispatch_id=req.dispatch_id,
        success=req.success,
        output=req.output,
        error=req.error,
        confidence=req.confidence,
    )
