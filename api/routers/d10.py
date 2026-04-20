"""
AEGIS API — D10 Budget Router
=================================
Director-facing endpoints for Resource Management:
  - GET: Budget summary (cap, spent, remaining, %)
  - GET: Transaction history
  - POST: Set budget cap (onboarding)
  - POST: Record a cost (used internally by Directorates, exposed for testing)
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.deps import get_exception_channel, get_kill_switch

logger = logging.getLogger("aegis.api.routers.d10")

router = APIRouter(prefix="/d10", tags=["D10 Resource Management"])

# ---------------------------------------------------------------------------
# Module-level singleton for the BudgetTracker
# ---------------------------------------------------------------------------

_budget_tracker = None


def _get_tracker():
    """Return the singleton BudgetTracker, or None if not yet initialized."""
    return _budget_tracker


# ---------------------------------------------------------------------------
# POST — Initialize budget (onboarding)
# ---------------------------------------------------------------------------

class BudgetInitRequest(BaseModel):
    hard_cap: float = Field(..., gt=0.0, description="Budget ceiling in USD")
    warning_threshold: float = Field(default=0.8, ge=0.0, le=1.0)


@router.post("/init", summary="Initialize budget cap (Director onboarding)")
async def init_budget(req: BudgetInitRequest) -> dict[str, Any]:
    """
    Director: Set the hard budget cap during onboarding.
    This can only be called once — subsequent calls require a system reset.
    """
    global _budget_tracker

    if _budget_tracker is not None:
        return {
            "success": False,
            "error": "Budget already initialized. Reset required to change cap.",
            "current": _budget_tracker.get_summary(),
        }

    from directorates.D10_Resource.budget_tracker import BudgetTracker

    _budget_tracker = BudgetTracker(
        hard_cap=req.hard_cap,
        exception_channel=get_exception_channel(),
        kill_switch=get_kill_switch(),
        warning_threshold=req.warning_threshold,
    )

    return {
        "success": True,
        "budget": _budget_tracker.get_summary(),
    }


# ---------------------------------------------------------------------------
# GET — Budget summary
# ---------------------------------------------------------------------------

@router.get("/summary", summary="Get current budget summary")
async def get_summary() -> dict[str, Any]:
    """Returns the current budget state: cap, spent, remaining, usage %."""
    tracker = _get_tracker()
    if tracker is None:
        return {"error": "Budget not initialized. Call POST /d10/init first."}
    return tracker.get_summary()


# ---------------------------------------------------------------------------
# GET — Transaction history
# ---------------------------------------------------------------------------

@router.get("/transactions", summary="Get cost transaction history")
async def get_transactions(limit: int = 50) -> list[dict[str, Any]]:
    """Returns the most recent cost transactions."""
    tracker = _get_tracker()
    if tracker is None:
        return []
    return tracker.get_transactions(limit=limit)


# ---------------------------------------------------------------------------
# POST — Record cost (internal use / testing)
# ---------------------------------------------------------------------------

class RecordCostRequest(BaseModel):
    amount: float = Field(..., gt=0.0)
    source_directorate: str
    description: str
    mission_id: str | None = None


@router.post("/record-cost", summary="Record a cost transaction")
async def record_cost(req: RecordCostRequest) -> dict[str, Any]:
    """
    Record a cost against the budget.
    Used internally by Directorates during operation, exposed here for testing.
    """
    tracker = _get_tracker()
    if tracker is None:
        return {"error": "Budget not initialized. Call POST /d10/init first."}

    result = tracker.record_cost(
        amount=req.amount,
        source_directorate=req.source_directorate,
        description=req.description,
        mission_id=req.mission_id,
    )
    result["budget"] = tracker.get_summary()
    return result
