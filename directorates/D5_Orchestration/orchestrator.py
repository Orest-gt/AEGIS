"""
D5 — Orchestration: Task Router
===================================
The inter-Directorate routing engine for AEGIS.

D5 sits between D11 (Strategic Command) and all other Directorates.
It receives missions from D11, converts tasks into A2A TaskAssignments,
dispatches them to the target Directorate, and collects TaskResults.

It does NOT execute tasks — it routes them and tracks delivery state.

Blueprint Role:
  - Receive structured mission plans from D11.
  - Convert D11 tasks into canonical A2A TaskAssignment messages.
  - Dispatch to target Directorate via the agent registry.
  - Collect TaskResults and report back to D11.
  - Enforce Kill Switch checks before dispatching.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from core.a2a_types.messages import (
    AgentMessage,
    DirectorateID,
    MessagePriority,
    TaskAssignment,
    TaskResult,
)

if TYPE_CHECKING:
    from core.exceptions_channel import AsyncExceptionChannel
    from core.kill_switch import KillSwitch

logger = logging.getLogger("aegis.directorates.D5_Orchestration")

# LangGraph integration
try:
    from langgraph.graph import StateGraph, END
    from typing import TypedDict
    LANGGRAPH_AVAILABLE = True
    
    # LangGraph workflow state
    class WorkflowState(TypedDict):
        """State for LangGraph workflow."""
        mission_id: str
        task_id: str
        target_directorate: str
        objective: str
        priority: str
        input_data: dict
        dispatch_result: dict
        completed: bool
        error: str | None
    
except ImportError:
    LANGGRAPH_AVAILABLE = False
    logger.warning("LangGraph not available - using simple routing fallback")


# ---------------------------------------------------------------------------
# Dispatch Tracking
# ---------------------------------------------------------------------------


class DispatchStatus(str, Enum):
    """Status of a dispatched task."""
    QUEUED = "QUEUED"            # Waiting for Directorate to accept
    DISPATCHED = "DISPATCHED"    # Sent to target Directorate
    ACKNOWLEDGED = "ACKNOWLEDGED"  # Directorate confirmed receipt
    COMPLETED = "COMPLETED"      # Result received
    FAILED = "FAILED"            # Target reported failure
    BLOCKED = "BLOCKED"          # Kill Switch halted the branch


class DispatchRecord(BaseModel):
    """Tracks a single dispatched task assignment."""
    dispatch_id: str = Field(default_factory=lambda: f"dsp_{uuid4().hex[:8]}")
    mission_id: str
    task_id: str
    target_directorate: str
    status: DispatchStatus = DispatchStatus.QUEUED
    assignment: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    dispatched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    error: str | None = None


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


class Orchestrator:
    """
    D5's core engine — the task routing layer.

    Responsibilities:
      - Convert D11 mission tasks into A2A TaskAssignments.
      - Check Kill Switch before dispatching (abort if branch halted).
      - Maintain a dispatch ledger for provenance tracking.
      - Accept TaskResults and route them back to D11.

    Agent Registry:
      In Phase 1, the agent registry is a simple dict mapping
      DirectorateID → handler callable. In later phases, this
      becomes a dynamic discovery system.
    """

    def __init__(
        self,
        kill_switch: KillSwitch | None = None,
        exception_channel: AsyncExceptionChannel | None = None,
    ):
        self._kill_switch = kill_switch
        self._exception_channel = exception_channel

        # Agent registry: DirectorateID string → handler
        # Handlers are callables that accept a TaskAssignment dict
        # and return a TaskResult dict. In Phase 1 these are stubs.
        self._registry: dict[str, Any] = {}

        # Dispatch ledger: dispatch_id → DispatchRecord
        self._dispatches: dict[str, DispatchRecord] = {}

        # Message log: ordered list of all A2A messages routed
        self._message_log: list[dict[str, Any]] = []

        # LangGraph workflow graph
        self._workflow_graph = None
        if LANGGRAPH_AVAILABLE:
            self._build_workflow_graph()

        logger.info("D5 Orchestrator initialized.")

    # -------------------------------------------------------------------
    # LangGraph Workflow
    # -------------------------------------------------------------------

    def _build_workflow_graph(self) -> None:
        """Build LangGraph workflow for task orchestration."""
        if not LANGGRAPH_AVAILABLE:
            return
            
        try:
            workflow = StateGraph(WorkflowState)
            
            # Define workflow nodes
            workflow.add_node("check_kill_switch", self._workflow_check_kill_switch)
            workflow.add_node("dispatch_task", self._workflow_dispatch_task)
            workflow.add_node("notify_d11", self._workflow_notify_d11)
            
            # Define workflow edges
            workflow.set_entry_point("check_kill_switch")
            workflow.add_conditional_edges(
                "check_kill_switch",
                self._should_dispatch,
                {
                    "dispatch": "dispatch_task",
                    "blocked": END
                }
            )
            workflow.add_edge("dispatch_task", "notify_d11")
            workflow.add_edge("notify_d11", END)
            
            self._workflow_graph = workflow.compile()
            logger.info("D5 LangGraph workflow graph initialized")
            
        except Exception as e:
            logger.error("Failed to build LangGraph workflow: %s", e)
            self._workflow_graph = None

    def _workflow_check_kill_switch(self, state: WorkflowState) -> WorkflowState:
        """Workflow node: Check Kill Switch before dispatch."""
        target = state["target_directorate"]
        if self._kill_switch and self._kill_switch.is_branch_halted(target):
            state["error"] = f"Kill Switch: branch '{target}' is halted."
            state["completed"] = True
            logger.warning(f"LangGraph workflow blocked by Kill Switch: {target}")
        return state

    def _workflow_dispatch_task(self, state: WorkflowState) -> WorkflowState:
        """Workflow node: Dispatch task to target Directorate."""
        try:
            result = self._dispatch_task_internal(
                mission_id=state["mission_id"],
                task_id=state["task_id"],
                target_directorate=state["target_directorate"],
                objective=state["objective"],
                priority=state["priority"],
                input_data=state["input_data"]
            )
            state["dispatch_result"] = result
            state["completed"] = True
        except Exception as e:
            state["error"] = str(e)
            state["completed"] = True
        return state

    def _workflow_notify_d11(self, state: WorkflowState) -> WorkflowState:
        """Workflow node: Notify D11 of task completion."""
        if state.get("dispatch_result"):
            try:
                # Find dispatch record and notify D11
                dispatch_id = state["dispatch_result"].get("dispatch_id")
                record = self._dispatches.get(dispatch_id)
                if record:
                    self._notify_d11(record)
            except Exception as e:
                logger.error(f"LangGraph workflow failed to notify D11: {e}")
        return state

    def _should_dispatch(self, state: WorkflowState) -> str:
        """Determine if task should be dispatched based on Kill Switch check."""
        if state.get("error"):
            return "blocked"
        return "dispatch"

    def _dispatch_task_internal(
        self,
        mission_id: str,
        task_id: str,
        target_directorate: str,
        objective: str,
        priority: str = "NORMAL",
        input_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Internal dispatch method used by both simple and LangGraph workflows."""
        # Create A2A TaskAssignment
        assignment = TaskAssignment(
            assigned_by=DirectorateID.D5_ORCHESTRATION,
            assigned_to=DirectorateID(target_directorate)
            if target_directorate in [d.value for d in DirectorateID]
            else DirectorateID.D5_ORCHESTRATION,
            mission_id=mission_id,
            objective=objective,
            constraints={},
            priority=MessagePriority(priority),
            input_data=input_data or {},
        )

        # Create dispatch record
        record = DispatchRecord(
            mission_id=mission_id,
            task_id=task_id,
            target_directorate=target_directorate,
            status=DispatchStatus.DISPATCHED,
            assignment=json.loads(assignment.model_dump_json()),
        )
        self._dispatches[record.dispatch_id] = record

        # Log the A2A message
        a2a_msg = AgentMessage(
            sender=DirectorateID.D5_ORCHESTRATION,
            recipient=assignment.assigned_to,
            priority=assignment.priority,
            subject=f"TaskAssignment: {objective[:100]}",
            payload=record.assignment,
            correlation_id=assignment.task_id,
        )
        self._message_log.append(json.loads(a2a_msg.model_dump_json()))

        # Invoke handler if registered
        handler = self._registry.get(target_directorate)
        if handler and callable(handler):
            try:
                result = handler(record.assignment)
                record.status = DispatchStatus.COMPLETED
                record.result = result
                record.completed_at = datetime.now(timezone.utc)
            except Exception as e:
                record.status = DispatchStatus.FAILED
                record.error = str(e)
                record.completed_at = datetime.now(timezone.utc)
                logger.error("D5 handler error for %s: %s", target_directorate, e)
        else:
            record.status = DispatchStatus.QUEUED

        return {
            "dispatch_id": record.dispatch_id,
            "status": record.status.value,
            "target": target_directorate,
        }

    # -------------------------------------------------------------------
    # Agent Registry
    # -------------------------------------------------------------------

    def register_directorate(self, directorate_id: str, handler: Any = None) -> None:
        """
        Register a Directorate agent with D5.
        The handler is the callable that processes TaskAssignments.
        """
        self._registry[directorate_id] = handler
        logger.info("D5 registered Directorate: %s", directorate_id)

    def get_registered(self) -> list[str]:
        """Return list of registered Directorate IDs."""
        return list(self._registry.keys())

    # -------------------------------------------------------------------
    # Task Dispatch
    # -------------------------------------------------------------------

    def _notify_d11(self, record: DispatchRecord) -> None:
        """Route the task result strictly back to D11 command via internal backbone."""
        try:
            from api.routers.d11 import _get_executive
            exe = _get_executive()
            error_str = record.error if record.status == DispatchStatus.FAILED else None
            output = record.result.get("output", {}) if record.result else {}
            # Hit D11's internal method directly as they share the process backbone
            res = exe.complete_task(
                mission_id=record.mission_id,
                task_id=record.task_id,
                output_data=output,
                error=error_str
            )
            
            # Automatically pipeline newly unblocked tasks into D5
            if res and "next_ready_tasks" in res:
                for t in res["next_ready_tasks"]:
                    self.dispatch_task(
                        mission_id=res["mission_id"],
                        task_id=t["task_id"],
                        target_directorate=t["target_directorate"],
                        objective=t.get("description", "No objective provided"),
                        priority=t.get("priority", "NORMAL"),
                        input_data=t.get("input_data", {}),  # pipeline propagation
                    )
        except Exception as e:
            logger.error("D5 failed to notify D11 for dispatch %s: %s", record.dispatch_id, e)

    def dispatch_task(
        self,
        mission_id: str,
        task_id: str,
        target_directorate: str,
        objective: str,
        priority: str = "NORMAL",
        constraints: dict[str, Any] | None = None,
        input_data: dict[str, Any] | None = None,
        use_langgraph: bool = True,
    ) -> dict[str, Any]:
        """
        Dispatch a task to a target Directorate.

        Steps:
          1. Check Kill Switch — abort if target branch is halted.
          2. Create A2A TaskAssignment.
          3. Record dispatch in the ledger.
          4. Route to the registered handler (or queue if not registered).

        Returns dispatch status and the assignment details.
        
        Args:
            use_langgraph: If True, use LangGraph workflow when available
        """
        # Use LangGraph workflow if available and enabled
        if use_langgraph and self._workflow_graph:
            try:
                initial_state: WorkflowState = {
                    "mission_id": mission_id,
                    "task_id": task_id,
                    "target_directorate": target_directorate,
                    "objective": objective,
                    "priority": priority,
                    "input_data": input_data or {},
                    "dispatch_result": {},
                    "completed": False,
                    "error": None
                }
                
                final_state = self._workflow_graph.invoke(initial_state)
                
                if final_state.get("error"):
                    return {
                        "dispatch_id": f"lg_{task_id[:8]}",
                        "status": "BLOCKED",
                        "error": final_state["error"],
                    }
                
                return final_state.get("dispatch_result", {})
                
            except Exception as e:
                logger.error(f"LangGraph workflow failed, falling back to simple dispatch: {e}")
        
        # Fallback: Simple dispatch without LangGraph
        # Kill Switch check
        if self._kill_switch and self._kill_switch.is_branch_halted(target_directorate):
            logger.warning(
                "🚫 D5 DISPATCH BLOCKED | target=%s is halted by Kill Switch.",
                target_directorate,
            )
            record = DispatchRecord(
                mission_id=mission_id,
                task_id=task_id,
                target_directorate=target_directorate,
                status=DispatchStatus.BLOCKED,
                error=f"Kill Switch: branch '{target_directorate}' is halted.",
            )
            self._dispatches[record.dispatch_id] = record
            return {
                "dispatch_id": record.dispatch_id,
                "status": record.status.value,
                "error": record.error,
            }

        # Use internal dispatch method
        result = self._dispatch_task_internal(
            mission_id=mission_id,
            task_id=task_id,
            target_directorate=target_directorate,
            objective=objective,
            priority=priority,
            input_data=input_data
        )
        
        # Notify D11 if handler was invoked
        if result.get("status") in ["COMPLETED", "FAILED"]:
            dispatch_id = result.get("dispatch_id")
            record = self._dispatches.get(dispatch_id)
            if record:
                self._notify_d11(record)

        result["assignment_id"] = task_id
        return result

    def report_result(
        self,
        dispatch_id: str,
        success: bool,
        output: dict[str, Any] | None = None,
        error: str | None = None,
        confidence: float = 1.0,
    ) -> dict[str, Any]:
        """
        Report a TaskResult for a dispatched task.
        Called by the target Directorate after processing.
        """
        record = self._dispatches.get(dispatch_id)
        if record is None:
            return {"error": f"Dispatch '{dispatch_id}' not found."}

        result = TaskResult(
            task_id=uuid4(),
            source=DirectorateID(record.target_directorate)
            if record.target_directorate in [d.value for d in DirectorateID]
            else DirectorateID.D5_ORCHESTRATION,
            success=success,
            output=output or {},
            error_detail=error,
            confidence=confidence,
        )

        record.status = DispatchStatus.COMPLETED if success else DispatchStatus.FAILED
        record.result = json.loads(result.model_dump_json())
        record.completed_at = datetime.now(timezone.utc)
        if error:
            record.error = error

        logger.info(
            "D5 RESULT | dispatch=%s | success=%s | confidence=%.2f",
            dispatch_id, success, confidence,
        )
        
        self._notify_d11(record)

        return {
            "dispatch_id": dispatch_id,
            "status": record.status.value,
            "result_id": str(result.result_id),
        }

    # -------------------------------------------------------------------
    # Queries
    # -------------------------------------------------------------------

    def get_dispatch(self, dispatch_id: str) -> dict[str, Any] | None:
        """Get a specific dispatch record."""
        record = self._dispatches.get(dispatch_id)
        if record is None:
            return None
        return json.loads(record.model_dump_json())

    def get_dispatches(
        self,
        mission_id: str | None = None,
        status: DispatchStatus | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """List dispatch records, optionally filtered."""
        records = list(self._dispatches.values())
        if mission_id:
            records = [r for r in records if r.mission_id == mission_id]
        if status:
            records = [r for r in records if r.status == status]
        records = records[-limit:]
        return [json.loads(r.model_dump_json()) for r in records]

    def get_message_log(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return the A2A message log (most recent first)."""
        return list(reversed(self._message_log[-limit:]))

    def get_summary(self) -> dict[str, Any]:
        """D5 summary — dispatch counts by status."""
        status_counts: dict[str, int] = {}
        for r in self._dispatches.values():
            status_counts[r.status.value] = status_counts.get(r.status.value, 0) + 1

        return {
            "registered_directorates": self.get_registered(),
            "total_dispatches": len(self._dispatches),
            "dispatch_status": status_counts,
            "message_log_size": len(self._message_log),
        }


# Singleton Orchestrator instance for A2A handler
_orchestrator: Orchestrator | None = None


def _get_orchestrator() -> Orchestrator:
    """
    Get or create the singleton Orchestrator instance.
    
    Returns:
        The Orchestrator instance
    """
    global _orchestrator
    
    if _orchestrator is None:
        _orchestrator = Orchestrator()
        logger.info("D5 Orchestrator singleton initialized")
    
    return _orchestrator


def _handle_a2a_task(assignment: dict[str, Any]) -> dict[str, Any]:
    """
    A2A entrypoint for D5.
    
    For D5, the Orchestrator itself acts as the Director Agent.
    It routes tasks to other directorates and manages the dispatch process.
    
    Args:
        assignment: The task assignment (typically from D11)
        
    Returns:
        TaskResult with dispatch information
    """
    ta = TaskAssignment.model_validate(assignment)
    logger.info("D5 Orchestration received task from %s: %s", ta.assigned_by.value, ta.objective)
    
    try:
        # Get Orchestrator and dispatch task
        orchestrator = _get_orchestrator()
        
        # Extract dispatch parameters from task
        target_directorate = ta.input_data.get("target_directorate", "D3_Analysis")
        
        result = orchestrator.dispatch_task(
            mission_id=str(ta.mission_id),
            task_id=str(ta.task_id),
            target_directorate=target_directorate,
            objective=ta.objective,
            priority=ta.priority.value,
            input_data=ta.input_data
        )
        
        # Return as TaskResult
        tr = TaskResult(
            task_id=ta.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=result.get("status") in ["DISPATCHED", "COMPLETED"],
            output=result,
            confidence=0.9
        )
        
        return tr.model_dump(mode="json")
        
    except Exception as e:
        logger.error("D5 Orchestration failure: %s", e)
        
        tr = TaskResult(
            task_id=ta.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )
        return tr.model_dump(mode="json")
