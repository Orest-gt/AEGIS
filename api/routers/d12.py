"""
AEGIS API — D12 Gate Router
==============================
Director-facing endpoints for the Human-in-the-Loop gate:
  - GET: Gate status and pending approvals
  - POST: Approve or reject a pending action
  - POST: Opt-out / opt-in
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from api.deps import get_d12_gate
from api.websocket_manager import get_ws_manager
from core.d12_gate import D12Gate

logger = logging.getLogger("aegis.api.routers.d12")

router = APIRouter(prefix="/d12", tags=["D12 Human-in-the-Loop"])


# ---------------------------------------------------------------------------
# GET — Gate status
# ---------------------------------------------------------------------------

@router.get("/status", summary="Get D12 gate status")
async def get_d12_status(
    gate: D12Gate = Depends(get_d12_gate),
) -> dict[str, Any]:
    """Returns whether D12 is enabled and how many actions are pending approval."""
    pending = gate.get_pending()
    return {
        "enabled": gate.is_enabled,
        "pending_approvals": len(pending),
        "pending": [
            {
                "approval_id": str(p.approval_id),
                "requesting_directorate": p.requesting_directorate.value,
                "action": p.action_description,
                "timestamp": p.timestamp.isoformat(),
            }
            for p in pending
        ],
    }


# ---------------------------------------------------------------------------
# POST — Approve / Reject
# ---------------------------------------------------------------------------

class ApprovalDecision(BaseModel):
    approval_id: str  # UUID as string


@router.post("/approve", summary="Approve a pending action")
async def approve_action(
    req: ApprovalDecision,
    gate: D12Gate = Depends(get_d12_gate),
) -> dict[str, Any]:
    """Director: Approve a critical action that was paused by D12."""
    uid = UUID(req.approval_id)
    success = gate.approve(uid)

    if success:
        manager = get_ws_manager()
        await manager.broadcast({
            "type": "D12_APPROVED",
            "payload": {"approval_id": req.approval_id},
        })

    return {"success": success, "approval_id": req.approval_id}


@router.post("/reject", summary="Reject a pending action")
async def reject_action(
    req: ApprovalDecision,
    gate: D12Gate = Depends(get_d12_gate),
) -> dict[str, Any]:
    """Director: Reject a critical action. The requesting Directorate is notified."""
    uid = UUID(req.approval_id)
    success = gate.reject(uid)

    if success:
        manager = get_ws_manager()
        await manager.broadcast({
            "type": "D12_REJECTED",
            "payload": {"approval_id": req.approval_id},
        })

    return {"success": success, "approval_id": req.approval_id}


# ---------------------------------------------------------------------------
# POST — Opt-out / Opt-in
# ---------------------------------------------------------------------------

class OptOutRequest(BaseModel):
    confirmation: str


@router.post("/opt-out", summary="Opt out of D12 (Director only)")
async def opt_out(
    req: OptOutRequest,
    gate: D12Gate = Depends(get_d12_gate),
) -> dict[str, Any]:
    """
    Director-only: Disable the Human-in-the-Loop gate.
    Requires explicit confirmation string. Cryptographically logged.
    """
    success = gate.opt_out(director_confirmation=req.confirmation)
    return {"success": success, "enabled": gate.is_enabled}


@router.post("/opt-in", summary="Re-enable D12")
async def opt_in(
    gate: D12Gate = Depends(get_d12_gate),
) -> dict[str, Any]:
    """Re-enable D12 gate. Can be called at any time."""
    gate.opt_in()
    return {"success": True, "enabled": gate.is_enabled}
