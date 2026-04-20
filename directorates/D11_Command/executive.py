"""
D11 — Strategic Command: Executive Agent
============================================
The supreme command layer of AEGIS.

Responsibilities:
  - Accept high-level objectives from the Director.
  - Decompose objectives into ordered task plans.
  - Track mission lifecycle (PENDING → ACTIVE → COMPLETED/FAILED).
  - Evaluate task results and trigger re-planning if needed.
  - Gate critical missions through D12 if HITL is enabled.

The Executive does NOT execute tasks directly — it produces
structured Mission plans that D5 (Orchestration) dispatches.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from directorates.D11_Command.mission import (
    Mission,
    MissionStatus,
    Task,
    TaskPriority,
    TaskStatus,
)

if TYPE_CHECKING:
    from core.d12_gate import D12Gate
    from core.exceptions_channel import AsyncExceptionChannel

logger = logging.getLogger("aegis.directorates.D11_Command")

_MISSIONS_STATE_FILE = Path("state/d11_missions.json")

# Singleton Ollama backend
_ollama_backend = None


def _get_ollama_backend():
    """Get or create Ollama backend singleton for Executive Agent."""
    global _ollama_backend
    if _ollama_backend is None:
        from core.backends.ollama_backend import OllamaBackend
        _ollama_backend = OllamaBackend()
    return _ollama_backend


# ---------------------------------------------------------------------------
# Missions State (persisted)
# ---------------------------------------------------------------------------


class MissionsState:
    """Manages the collection of active and completed missions."""

    def __init__(self):
        self.missions: dict[str, Mission] = {}
        self._load()

    def _load(self) -> None:
        """Load missions from disk."""
        if _MISSIONS_STATE_FILE.exists():
            try:
                data = json.loads(_MISSIONS_STATE_FILE.read_text(encoding="utf-8"))
                for m_data in data.get("missions", []):
                    m = Mission.model_validate(m_data)
                    self.missions[m.mission_id] = m
                logger.info("D11 loaded %d missions from state.", len(self.missions))
            except Exception as e:
                logger.error("Failed to load D11 state: %s — starting fresh.", e)

    def persist(self) -> None:
        """Persist missions to disk."""
        _MISSIONS_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "missions": [
                json.loads(m.model_dump_json())
                for m in self.missions.values()
            ]
        }
        _MISSIONS_STATE_FILE.write_text(
            json.dumps(payload, indent=2),
            encoding="utf-8",
        )


# ---------------------------------------------------------------------------
# Executive Agent
# ---------------------------------------------------------------------------


class Executive:
    """
    D11's core engine — the strategic command layer.

    The Executive receives objectives, plans missions, and
    tracks their execution. It does NOT run tasks — it delegates
    to D5 (Orchestration) via structured Mission plans.
    """

    def __init__(
        self,
        exception_channel: AsyncExceptionChannel | None = None,
        d12_gate: D12Gate | None = None,
        llm_model: str = "llama3.3",
    ):
        self._exception_channel = exception_channel
        self._d12_gate = d12_gate
        self._state = MissionsState()
        self._llm_model = llm_model

        logger.info(
            "D11 Executive initialized | active missions: %d | LLM: %s",
            len(self._state.missions),
            llm_model,
        )

    # -------------------------------------------------------------------
    # Mission Creation
    # -------------------------------------------------------------------

    def create_mission(
        self,
        title: str,
        objective: str,
        tasks: list[dict[str, Any]] | None = None,
        context: dict[str, Any] | None = None,
    ) -> Mission:
        """
        Create a new mission from a Director objective.

        Args:
            title: Short mission name.
            objective: Detailed description of the goal.
            tasks: Optional pre-defined task list. If None, mission
                   starts in PLANNING status for decomposition.
            context: Additional metadata.

        Returns:
            The created Mission object.
        """
        mission = Mission(
            title=title,
            objective=objective,
            context=context or {},
        )

        if tasks:
            for t_data in tasks:
                task = Task(**t_data)
                mission.tasks.append(task)
            mission.status = MissionStatus.PENDING
        else:
            mission.status = MissionStatus.PLANNING

        self._state.missions[mission.mission_id] = mission
        self._state.persist()

        logger.info(
            "D11 MISSION CREATED | id=%s | title='%s' | tasks=%d | status=%s",
            mission.mission_id, title, len(mission.tasks), mission.status.value,
        )
        
        # If mission is in PLANNING status, auto-decompose using LLM
        if mission.status == MissionStatus.PLANNING:
            asyncio.run(self._decompose_objective(mission))
        
        return mission

    async def _decompose_objective(self, mission: Mission) -> None:
        """
        Use LLM to decompose objective into tasks.
        
        Args:
            mission: Mission in PLANNING status to decompose
        """
        ollama = _get_ollama_backend()
        
        try:
            # Use LLM to decompose objective into structured task plan
            messages = [
                {
                    "role": "system",
                    "content": """You are a CIA-grade mission planner. Decompose objectives into ordered tasks.
                    
                    Available Directorates:
                    - D1: Collection (DuckDuckGo, web scraping)
                    - D2: Validation (domain scoring, URL validation)
                    - D3: Analysis (image, video, audio, text analysis)
                    - D4: Knowledge (Neo4j graph storage)
                    - D5: Orchestration (task routing)
                    - D6: Supervision (checkpointing, recovery)
                    - D7: Communication (report generation)
                    - D8: Dissemination (content distribution)
                    - D9: Counterintelligence (threat detection)
                    - D10: Resource Management (resource caps)
                    - D11: Command (strategic planning)
                    - D12: Human-in-the-Loop (approval gate)
                    - D13: RDE (development, security)
                    
                    Return a JSON response with 'tasks' array. Each task needs:
                    - title: Short task name
                    - target_directorate: D1-D13 code
                    - objective: Detailed description
                    - priority: LOW/NORMAL/HIGH/CRITICAL
                    - depends_on: Array of task indices this depends on (empty if no deps)
                    """
                },
                {
                    "role": "user",
                    "content": f"Decompose this mission into tasks:\n\nTitle: {mission.title}\nObjective: {mission.objective}"
                }
            ]
            
            response = await ollama.chat(
                model=self._llm_model,
                messages=messages,
                json_format=True
            )
            
            # Parse LLM response and create tasks
            import json
            try:
                plan_data = json.loads(response)
                tasks_data = plan_data.get("tasks", [])
                
                for i, t_data in enumerate(tasks_data):
                    # Map string priority to enum
                    priority_str = t_data.get("priority", "NORMAL").upper()
                    priority_map = {
                        "LOW": TaskPriority.LOW,
                        "NORMAL": TaskPriority.NORMAL,
                        "HIGH": TaskPriority.HIGH,
                        "CRITICAL": TaskPriority.CRITICAL
                    }
                    priority = priority_map.get(priority_str, TaskPriority.NORMAL)
                    
                    # Handle dependencies
                    depends_on = t_data.get("depends_on", [])
                    if depends_on:
                        # Convert indices to task IDs (will be resolved after creation)
                        depends_on = [f"task_{idx}" for idx in depends_on]
                    
                    task = Task(
                        title=t_data.get("title", f"Task {i+1}"),
                        target_directorate=t_data.get("target_directorate", "D5"),
                        objective=t_data.get("objective", ""),
                        priority=priority,
                        depends_on=depends_on
                    )
                    mission.tasks.append(task)
                
                # Resolve dependencies to actual task IDs
                for i, task in enumerate(mission.tasks):
                    if task.depends_on:
                        resolved_deps = []
                        for dep in task.depends_on:
                            if dep.startswith("task_"):
                                dep_idx = int(dep.split("_")[1])
                                if dep_idx < len(mission.tasks):
                                    resolved_deps.append(mission.tasks[dep_idx].task_id)
                        task.depends_on = resolved_deps
                
                mission.status = MissionStatus.PENDING
                self._state.persist()
                
                logger.info(
                    "D11 AUTO-DECOMPOSED | mission=%s | tasks=%d",
                    mission.mission_id,
                    len(mission.tasks)
                )
                
            except json.JSONDecodeError as e:
                logger.warning("Failed to parse LLM task plan: %s", e)
                # Keep mission in PLANNING status for manual intervention
                
        except Exception as e:
            logger.error("LLM decomposition failed: %s", e)
            # Keep mission in PLANNING status for manual intervention

    # -------------------------------------------------------------------
    # Mission Lifecycle
    # -------------------------------------------------------------------

    def start_mission(self, mission_id: str) -> dict[str, Any]:
        """
        Start a mission — transitions from PENDING to ACTIVE.
        Returns the list of tasks ready for dispatch.
        """
        mission = self._state.missions.get(mission_id)
        if mission is None:
            return {"error": f"Mission '{mission_id}' not found."}

        if mission.status not in (MissionStatus.PENDING, MissionStatus.PLANNING):
            return {"error": f"Mission is in '{mission.status.value}' state, cannot start."}

        mission.status = MissionStatus.ACTIVE
        mission.started_at = datetime.now(timezone.utc)
        self._state.persist()

        ready = mission.next_pending_tasks
        logger.info(
            "D11 MISSION STARTED | id=%s | ready tasks: %d",
            mission_id, len(ready),
        )

        return {
            "mission_id": mission_id,
            "status": mission.status.value,
            "ready_tasks": [json.loads(t.model_dump_json()) for t in ready],
        }

    def complete_task(
        self,
        mission_id: str,
        task_id: str,
        output_data: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        """
        Report a task completion (success or failure).
        Updates mission progress and checks for mission completion.
        """
        mission = self._state.missions.get(mission_id)
        if mission is None:
            return {"error": f"Mission '{mission_id}' not found."}

        task = next((t for t in mission.tasks if t.task_id == task_id), None)
        if task is None:
            return {"error": f"Task '{task_id}' not found in mission '{mission_id}'."}

        now = datetime.now(timezone.utc)

        if error:
            task.status = TaskStatus.FAILED
            task.error = error
            task.completed_at = now
            logger.warning(
                "D11 TASK FAILED | mission=%s | task=%s | error: %s",
                mission_id, task_id, error[:100],
            )

            # If a CRITICAL task fails, the entire mission fails
            if task.priority == TaskPriority.CRITICAL:
                mission.status = MissionStatus.FAILED
                mission.completed_at = now
                mission.result_summary = f"Critical task '{task.title}' failed: {error}"
                self._state.persist()

                if self._exception_channel:
                    self._exception_channel.fire_budget_warning(
                        current_pct=0,
                        cap=0,
                    )

                return {
                    "mission_id": mission_id,
                    "task_id": task_id,
                    "task_status": "FAILED",
                    "mission_status": "FAILED",
                    "reason": mission.result_summary,
                }
        else:
            task.status = TaskStatus.COMPLETED
            task.output_data = output_data or {}
            task.completed_at = now
            logger.info(
                "D11 TASK COMPLETED | mission=%s | task=%s | progress=%.0f%%",
                mission_id, task_id, mission.progress * 100,
            )

        # Check for mission completion
        if mission.progress >= 1.0 and mission.status != MissionStatus.COMPLETED:
            mission.status = MissionStatus.COMPLETED
            mission.completed_at = now
            mission.result_summary = "All tasks completed successfully. Branching evaluation initiated."
            logger.info("D11 MISSION COMPLETED | id=%s", mission_id)

            # 1. Autonomously dispatch D7_Communication for final report delivery
            try:
                from api.routers.d5 import _get_orchestrator
                merged_data = {"avg_reliability": 0.0, "confidence": 0.0}
                for t in mission.tasks:
                    merged_data.update(t.output_data)

                _get_orchestrator().dispatch_task(
                    mission_id=mission_id,
                    task_id=f"report_{mission_id[:8]}",
                    target_directorate="D7",
                    objective=f"Generate final Intelligence Report for: {mission.title}",
                    priority="HIGH",
                    input_data=merged_data
                )
            except Exception as e:
                logger.error("Failed to route final D7 report: %s", e)

            # 2. Autonomous Branching Evaluation
            self._evaluate_branching(mission)

        # ------------------------------------------------------------------
        # Dependency Propagation: push completed task's output into
        # the input_data of any task that declares it as a dependency.
        # This is the D1 → D2 → D3 → D4 data handshake mechanism.
        # ------------------------------------------------------------------
        for candidate in mission.tasks:
            if (
                task_id in candidate.depends_on
                and candidate.status == TaskStatus.PENDING
            ):
                candidate.input_data.update(task.output_data)
                # Ensure avg_reliability and confidence are propagated if present
                if "avg_reliability" in task.output_data:
                    candidate.input_data["avg_reliability"] = task.output_data["avg_reliability"]
                
                logger.debug(
                    "D11 PIPELINE INJECT | task=%s → dependent=%s | keys=%s",
                    task_id, candidate.task_id, list(task.output_data.keys()),
                )

        # Find newly unblocked tasks
        ready = mission.next_pending_tasks
        self._state.persist()

        return {
            "mission_id": mission_id,
            "task_id": task_id,
            "task_status": task.status.value,
            "mission_status": mission.status.value,
            "progress": round(mission.progress * 100, 1),
            "next_ready_tasks": [json.loads(t.model_dump_json()) for t in ready],
        }

    def _evaluate_branching(self, mission: Mission) -> None:
        """Analyzes mission findings and spawns sub-missions if triggers met."""
        # Cap branching depth at 1 as per Director's mandate
        current_depth = mission.context.get("branch_depth", 0)
        if current_depth >= 1:
            return

        # Scan for high-relevance entities in all completed tasks
        triggers = []
        for task in mission.tasks:
            entities = task.output_data.get("entities", [])
            for ent in entities:
                try:
                    name = ent.get("name")
                    rel = float(ent.get("relevance", 0))
                    logger.info("D11 BRANCHING | Evaluating entity: %s (relevance=%.2f)", name, rel)
                    if rel > 0.85:
                        triggers.append(ent)
                except (ValueError, TypeError):
                    continue

        if triggers:
            # Sort by relevance and take top 2 to avoid manifest bloat
            triggers.sort(key=lambda x: x.get("relevance", 0), reverse=True)
            for trigger in triggers[:2]:
                name = trigger.get("name")
                e_type = trigger.get("type", "ENTITY")
                
                sub_objective = f"Deep Dive Investigation: {e_type} '{name}' found during {mission.title}."
                
                logger.info("D11 BRANCHING | Spawning sub-mission for: %s", name)
                
                self.create_mission(
                    title=f"DEEP DIVE: {name}",
                    objective=sub_objective,
                    context={
                        "parent_mission_id": mission.mission_id,
                        "branch_depth": current_depth + 1,
                        "origin_entity": name
                    }
                )
            self._state.persist()

    def abort_mission(self, mission_id: str, reason: str) -> dict[str, Any]:
        """Director-initiated mission abort."""
        mission = self._state.missions.get(mission_id)
        if mission is None:
            return {"error": f"Mission '{mission_id}' not found."}

        mission.status = MissionStatus.ABORTED
        mission.completed_at = datetime.now(timezone.utc)
        mission.result_summary = f"Aborted by Director: {reason}"
        self._state.persist()

        logger.warning("D11 MISSION ABORTED | id=%s | reason: %s", mission_id, reason)
        return {"mission_id": mission_id, "status": "ABORTED", "reason": reason}

    def pause_mission(self, mission_id: str) -> dict[str, Any]:
        """Pause a mission (D12 gate or Director hold)."""
        mission = self._state.missions.get(mission_id)
        if mission is None:
            return {"error": f"Mission '{mission_id}' not found."}

        mission.status = MissionStatus.PAUSED
        self._state.persist()

        logger.info("D11 MISSION PAUSED | id=%s", mission_id)
        return {"mission_id": mission_id, "status": "PAUSED"}

    # -------------------------------------------------------------------
    # Queries
    # -------------------------------------------------------------------

    def get_mission(self, mission_id: str) -> dict[str, Any] | None:
        """Get full mission details."""
        mission = self._state.missions.get(mission_id)
        if mission is None:
            return None
        res = json.loads(mission.model_dump_json())
        res["progress"] = round(mission.progress, 2)
        return res

    def get_all_missions(self, status: MissionStatus | None = None) -> list[dict[str, Any]]:
        """List all missions, optionally filtered by status."""
        missions = self._state.missions.values()
        if status:
            missions = [m for m in missions if m.status == status]
        return [
            {
                "mission_id": m.mission_id,
                "title": m.title,
                "status": m.status.value,
                "progress": round(m.progress * 100, 1),
                "task_count": len(m.tasks),
                "created_at": m.created_at.isoformat(),
            }
            for m in missions
        ]

    def get_summary(self) -> dict[str, Any]:
        """D11 summary — mission counts by status."""
        status_counts: dict[str, int] = {}
        for m in self._state.missions.values():
            status_counts[m.status.value] = status_counts.get(m.status.value, 0) + 1

        return {
            "total_missions": len(self._state.missions),
            "status_distribution": status_counts,
        }
