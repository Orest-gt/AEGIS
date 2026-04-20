"""
AEGIS API — Kill Switch Router
=================================
Director-facing endpoints for the Circuit Breaker / Kill Switch:
  - GET: Current system status
  - POST: Halt system or branch
  - POST: Resume (Director authorization required)
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from api.deps import get_kill_switch
from api.websocket_manager import get_ws_manager
from core.kill_switch import KillSwitch, SystemStatus

logger = logging.getLogger("aegis.api.routers.kill_switch")

router = APIRouter(prefix="/kill-switch", tags=["Kill Switch"])


# ---------------------------------------------------------------------------
# GET — System status
# ---------------------------------------------------------------------------

@router.get("/status", summary="Get current system status")
async def get_status(
    ks: KillSwitch = Depends(get_kill_switch),
) -> dict[str, Any]:
    """Returns the current Kill Switch status and any active halted branches."""
    return {
        "status": ks.status.value,
        "is_operational": ks.is_operational,
        "halted_branches": list(ks._state.active_halted_branches),
        "total_halt_records": len(ks._state.halt_records),
    }


# ---------------------------------------------------------------------------
# POST — Halt system
# ---------------------------------------------------------------------------

class HaltRequest(BaseModel):
    reason: str
    source: str = "Director"


@router.post("/halt", summary="Full system halt")
async def halt_system(
    req: HaltRequest,
    ks: KillSwitch = Depends(get_kill_switch),
) -> dict[str, str]:
    """
    Director: Trigger a full system halt.
    All Directorates will stop. Only authorize_resume can restart.
    """
    ks.halt_system(reason=req.reason, source=req.source)

    manager = get_ws_manager()
    await manager.broadcast({
        "type": "SYSTEM_HALT",
        "payload": {"reason": req.reason, "source": req.source},
    })

    return {"status": "HALTED", "reason": req.reason}


class BranchHaltRequest(BaseModel):
    branch_id: str
    reason: str
    source: str = "Director"


@router.post("/halt-branch", summary="Halt a specific execution branch")
async def halt_branch(
    req: BranchHaltRequest,
    ks: KillSwitch = Depends(get_kill_switch),
) -> dict[str, str]:
    """Director: Halt a specific execution branch while the rest continues."""
    ks.halt_branch(branch_id=req.branch_id, reason=req.reason, source=req.source)
    return {"status": "PARTIAL_HALT", "branch": req.branch_id, "reason": req.reason}


# ---------------------------------------------------------------------------
# POST — Resume
# ---------------------------------------------------------------------------

class ResumeRequest(BaseModel):
    director_token: str


@router.post("/resume", summary="Resume system (Director authorization required)")
async def resume_system(
    req: ResumeRequest,
    ks: KillSwitch = Depends(get_kill_switch),
) -> dict[str, Any]:
    """
    Director-only: Resume the system from a halted state.
    Requires the correct DIRECTOR_TOKEN.
    """
    success = ks.authorize_resume(director_token=req.director_token)

    if not success:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Invalid Director authorization token.")

    manager = get_ws_manager()
    await manager.broadcast({
        "type": "SYSTEM_RESUMED",
        "payload": {"authorized_by": "Director"},
    })

    return {
        "success": True,
        "status": ks.status.value,
    }
