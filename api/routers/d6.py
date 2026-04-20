"""
AEGIS API — D6 Supervision Router
=====================================
Director-facing endpoints for Supervision & Recovery:
  - GET: Supervisor summary and agent health
  - POST: Register agents, save checkpoints, report crashes
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.deps import get_exception_channel, get_kill_switch

logger = logging.getLogger("aegis.api.routers.d6")

router = APIRouter(prefix="/d6", tags=["D6 Supervision & Recovery"])

# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_supervisor = None


def _get_supervisor():
    """Return the singleton Supervisor, lazy-initialized."""
    global _supervisor
    if _supervisor is None:
        from directorates.D6_Supervision.supervisor import Supervisor
        from directorates.D6_Supervision.checkpointer import CheckpointStore

        _supervisor = Supervisor(
            exception_channel=get_exception_channel(),
            kill_switch=get_kill_switch(),
            checkpoint_store=CheckpointStore(),
        )
    return _supervisor


# ---------------------------------------------------------------------------
# GET — Summary
# ---------------------------------------------------------------------------

@router.get("/summary", summary="Get D6 supervisor summary")
async def get_summary() -> dict[str, Any]:
    """Returns tracked agents, crash/recovery counts, and checkpoint stats."""
    return _get_supervisor().get_summary()


# ---------------------------------------------------------------------------
# GET — Agent statuses
# ---------------------------------------------------------------------------

@router.get("/agents", summary="Get all agent health statuses")
async def get_all_agents() -> list[dict[str, Any]]:
    """Returns health and crash history for all monitored agents."""
    return _get_supervisor().get_all_statuses()


@router.get("/agents/{agent_id}", summary="Get specific agent status")
async def get_agent(agent_id: str) -> dict[str, Any]:
    """Returns health and crash history for a specific agent."""
    result = _get_supervisor().get_agent_status(agent_id)
    if result is None:
        return {"error": f"Agent '{agent_id}' not registered with D6."}
    return result


# ---------------------------------------------------------------------------
# POST — Register agent
# ---------------------------------------------------------------------------

class RegisterAgentRequest(BaseModel):
    agent_id: str
    directorate: str
    max_retries: int = Field(default=3, ge=1, le=10)


@router.post("/register", summary="Register an agent for D6 monitoring")
async def register_agent(req: RegisterAgentRequest) -> dict[str, Any]:
    """Register an agent with D6 for health monitoring and crash recovery."""
    import json
    record = _get_supervisor().register_agent(
        agent_id=req.agent_id,
        directorate=req.directorate,
        max_retries=req.max_retries,
    )
    return {"registered": True, "agent": json.loads(record.model_dump_json())}


# ---------------------------------------------------------------------------
# POST — Report crash
# ---------------------------------------------------------------------------

class CrashReportRequest(BaseModel):
    agent_id: str
    error: str
    state_snapshot: dict[str, Any] | None = None


@router.post("/crash", summary="Report an agent crash")
async def report_crash(req: CrashReportRequest) -> dict[str, Any]:
    """Report a crash for a registered agent. D6 decides recovery or termination."""
    return _get_supervisor().report_crash(
        agent_id=req.agent_id,
        error=req.error,
        state_snapshot=req.state_snapshot,
    )


# ---------------------------------------------------------------------------
# POST — Save checkpoint
# ---------------------------------------------------------------------------

class SaveCheckpointRequest(BaseModel):
    agent_id: str
    state_data: dict[str, Any]
    description: str = ""


@router.post("/checkpoint", summary="Save an agent checkpoint")
async def save_checkpoint(req: SaveCheckpointRequest) -> dict[str, Any]:
    """Save a state checkpoint for an agent (for crash recovery)."""
    cp_id = _get_supervisor().save_checkpoint(
        agent_id=req.agent_id,
        state_data=req.state_data,
        description=req.description,
    )
    if cp_id is None:
        return {"error": f"Agent '{req.agent_id}' not registered with D6."}
    return {"checkpoint_id": cp_id, "agent_id": req.agent_id}


# ---------------------------------------------------------------------------
# POST — Heartbeat
# ---------------------------------------------------------------------------

@router.post("/heartbeat/{agent_id}", summary="Record agent heartbeat")
async def heartbeat(agent_id: str) -> dict[str, Any]:
    """Record a heartbeat for an agent, confirming it's alive."""
    ok = _get_supervisor().record_heartbeat(agent_id)
    return {"agent_id": agent_id, "acknowledged": ok}
