"""
AEGIS API — D11 Strategic Command Router
============================================
Director-facing endpoints for mission management:
  - POST: Create missions, start missions, report task completion
  - GET: Mission details, list missions, D11 summary
  - PUT: Abort or pause missions
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.deps import get_kill_switch, get_exception_channel
from directorates.D11_Command.executive import Executive, MissionStatus
from directorates.D11_Command.onboarding import OnboardingManager

logger = logging.getLogger("aegis.api.routers.d11")

router = APIRouter(prefix="/d11", tags=["D11 Strategic Command"])

# ---------------------------------------------------------------------------
# Module-level singletons
# ---------------------------------------------------------------------------

_executive = None
_onboarding_manager = None


def _get_executive():
    global _executive
    if _executive is None:
        _executive = Executive(exception_channel=get_exception_channel())
    return _executive


def _get_onboarding():
    global _onboarding_manager
    if _onboarding_manager is None:
        _onboarding_manager = OnboardingManager(
            exception_channel=get_exception_channel(),
            executive=_get_executive()
        )
    return _onboarding_manager


# ---------------------------------------------------------------------------
# POST — Onboarding
# ---------------------------------------------------------------------------

class StartOnboardingRequest(BaseModel):
    objective: str

@router.post("/onboarding/start", summary="Initiate D11 Onboarding sequence")
async def start_onboarding(req: StartOnboardingRequest) -> dict[str, Any]:
    return await _get_onboarding().start_session(req.objective)

class ClarifyOnboardingRequest(BaseModel):
    session_id: str
    answers: str

@router.post("/onboarding/clarify", summary="Provide clarification answers")
async def clarify_onboarding(req: ClarifyOnboardingRequest) -> dict[str, Any]:
    return await _get_onboarding().clarify(req.session_id, req.answers)

class AuthorizeMissionRequest(BaseModel):
    session_id: str
    director_token: str

@router.post("/onboarding/authorize", summary="Provide Digital Signature to deploy mission")
async def authorize_mission(req: AuthorizeMissionRequest) -> dict[str, Any]:
    from fastapi import HTTPException
    try:
        auth_data = _get_onboarding().authorize(req.session_id, req.director_token)
        mission_id = auth_data["mission_id"]
        
        # Automatic transition: Start mission and dispatch initial tasks to D5
        started = _get_executive().start_mission(mission_id)
        if "error" not in started:
            from api.routers.d5 import _get_orchestrator
            orch = _get_orchestrator()
            for t in started.get("ready_tasks", []):
                orch.dispatch_task(
                    mission_id=mission_id,
                    task_id=t["task_id"],
                    target_directorate=t["target_directorate"],
                    objective=t.get("description", "No objective provided"),
                    priority=t.get("priority", "NORMAL")
                )
        return auth_data
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

# ---------------------------------------------------------------------------
# GET — Summary
# ---------------------------------------------------------------------------

@router.get("/summary", summary="Get D11 command summary")
async def get_summary() -> dict[str, Any]:
    """Returns mission counts by status."""
    return _get_executive().get_summary()


# ---------------------------------------------------------------------------
# GET — List missions
# ---------------------------------------------------------------------------

@router.get("/missions", summary="List all missions")
async def list_missions(status: str | None = None) -> list[dict[str, Any]]:
    """List all missions, optionally filtered by status."""
    from directorates.D11_Command.mission import MissionStatus
    s = MissionStatus(status) if status else None
    return _get_executive().get_all_missions(status=s)


# ---------------------------------------------------------------------------
# GET — Mission details
# ---------------------------------------------------------------------------

@router.get("/missions/{mission_id}", summary="Get mission details")
async def get_mission(mission_id: str) -> dict[str, Any]:
    """Get full details of a specific mission."""
    result = _get_executive().get_mission(mission_id)
    if result is None:
        return {"error": f"Mission '{mission_id}' not found."}
    return result


# ---------------------------------------------------------------------------
# POST — Create mission
# ---------------------------------------------------------------------------

class TaskInput(BaseModel):
    title: str
    description: str
    target_directorate: str
    priority: str = "NORMAL"
    depends_on: list[str] = Field(default_factory=list)
    input_data: dict[str, Any] = Field(default_factory=dict)


class CreateMissionRequest(BaseModel):
    title: str
    objective: str
    tasks: list[TaskInput] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)


@router.post("/missions", summary="Create a new mission")
async def create_mission(req: CreateMissionRequest) -> dict[str, Any]:
    """Create a new mission with an optional pre-defined task plan."""
    import json
    tasks = [json.loads(t.model_dump_json()) for t in req.tasks] if req.tasks else None
    mission = _get_executive().create_mission(
        title=req.title,
        objective=req.objective,
        tasks=tasks,
        context=req.context,
    )
    return {"mission_id": mission.mission_id, "status": mission.status.value, "tasks": len(mission.tasks)}


# ---------------------------------------------------------------------------
# POST — Start mission
# ---------------------------------------------------------------------------

@router.post("/missions/{mission_id}/start", summary="Start a mission")
async def start_mission(mission_id: str) -> dict[str, Any]:
    """Transition a mission from PENDING to ACTIVE and get ready tasks."""
    return _get_executive().start_mission(mission_id)


# ---------------------------------------------------------------------------
# POST — Complete task
# ---------------------------------------------------------------------------

class CompleteTaskRequest(BaseModel):
    task_id: str
    output_data: dict[str, Any] | None = None
    error: str | None = None


@router.post("/missions/{mission_id}/complete-task", summary="Report task completion")
async def complete_task(mission_id: str, req: CompleteTaskRequest) -> dict[str, Any]:
    """Report a task as completed (with output) or failed (with error)."""
    return _get_executive().complete_task(
        mission_id=mission_id,
        task_id=req.task_id,
        output_data=req.output_data,
        error=req.error,
    )


# ---------------------------------------------------------------------------
# PUT — Abort / Pause mission
# ---------------------------------------------------------------------------

class AbortRequest(BaseModel):
    reason: str


@router.put("/missions/{mission_id}/abort", summary="Abort a mission")
async def abort_mission(mission_id: str, req: AbortRequest) -> dict[str, Any]:
    """Director-initiated mission abort."""
    return _get_executive().abort_mission(mission_id, req.reason)


@router.put("/missions/{mission_id}/pause", summary="Pause a mission")
async def pause_mission(mission_id: str) -> dict[str, Any]:
    """Pause an active mission."""
    return _get_executive().pause_mission(mission_id)
