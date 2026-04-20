"""
D6 — Supervision & Recovery: Supervisor Engine
==================================================
Agent health monitoring, crash detection, and recovery orchestration.

Blueprint Rules:
  - D6 monitors all active agents via heartbeats.
  - On agent crash: attempt recovery from latest checkpoint.
  - After max_retries exhausted: fire HALT via ASYNC_EXCEPTION, trigger Kill Switch.
  - D6 snapshot integrity is protected — D13 cannot modify this module's
    persisted state (enforced by sandbox, not by this code).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from pydantic import BaseModel, Field

from directorates.D6_Supervision.checkpointer import CheckpointStore, Checkpoint

if TYPE_CHECKING:
    from core.exceptions_channel import AsyncExceptionChannel
    from core.kill_switch import KillSwitch

logger = logging.getLogger("aegis.directorates.D6_Supervision")

_SUPERVISOR_STATE_FILE = Path("state/d6_supervisor.json")


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


class AgentHealth(str, Enum):
    """Agent health status as tracked by D6."""
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"      # Missed heartbeats but not crashed
    CRASHED = "CRASHED"        # Confirmed crash
    RECOVERING = "RECOVERING"  # Recovery in progress
    RECOVERED = "RECOVERED"    # Successfully recovered from crash
    TERMINATED = "TERMINATED"  # Max retries exhausted, halted permanently


class AgentRecord(BaseModel):
    """D6's internal record of a monitored agent."""
    agent_id: str
    directorate: str
    health: AgentHealth = AgentHealth.HEALTHY
    max_retries: int = 3
    crash_count: int = 0
    last_heartbeat: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_crash: datetime | None = None
    last_crash_error: str | None = None
    recovery_count: int = 0
    registered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SupervisorState(BaseModel):
    """Persisted D6 supervisor state."""
    agents: dict[str, AgentRecord] = Field(default_factory=dict)
    total_crashes: int = 0
    total_recoveries: int = 0


# ---------------------------------------------------------------------------
# Supervisor Engine
# ---------------------------------------------------------------------------


class Supervisor:
    """
    D6's core engine — monitors agent health, manages checkpoints,
    and orchestrates crash recovery.

    Recovery Protocol:
      1. Agent crashes → D6 records crash, increments crash_count.
      2. If crash_count <= max_retries: load latest checkpoint, attempt recovery.
      3. If crash_count > max_retries: TERMINATE agent, fire HALT exception,
         engage Kill Switch branch halt.
    """

    def __init__(
        self,
        exception_channel: AsyncExceptionChannel | None = None,
        kill_switch: KillSwitch | None = None,
        checkpoint_store: CheckpointStore | None = None,
    ):
        self._exception_channel = exception_channel
        self._kill_switch = kill_switch
        self._checkpoint_store = checkpoint_store or CheckpointStore()
        self._state = self._load_state()

        logger.info(
            "D6 Supervisor initialized | tracked agents: %d",
            len(self._state.agents),
        )

    # -------------------------------------------------------------------
    # State Persistence
    # -------------------------------------------------------------------

    def _load_state(self) -> SupervisorState:
        """Load persisted supervisor state or return default."""
        if _SUPERVISOR_STATE_FILE.exists():
            try:
                data = json.loads(_SUPERVISOR_STATE_FILE.read_text(encoding="utf-8"))
                return SupervisorState.model_validate(data)
            except Exception as e:
                logger.error("Failed to load D6 state: %s — starting fresh.", e)
        return SupervisorState()

    def _persist(self) -> None:
        """Persist supervisor state to disk."""
        _SUPERVISOR_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _SUPERVISOR_STATE_FILE.write_text(
            self._state.model_dump_json(indent=2),
            encoding="utf-8",
        )

    # -------------------------------------------------------------------
    # Agent Registration
    # -------------------------------------------------------------------

    def register_agent(
        self,
        agent_id: str,
        directorate: str,
        max_retries: int = 3,
    ) -> AgentRecord:
        """
        Register an agent for D6 monitoring.
        If already registered, update max_retries only.
        """
        if agent_id in self._state.agents:
            existing = self._state.agents[agent_id]
            existing.max_retries = max_retries
            logger.info("D6 updated agent '%s' (max_retries=%d)", agent_id, max_retries)
            self._persist()
            return existing

        record = AgentRecord(
            agent_id=agent_id,
            directorate=directorate,
            max_retries=max_retries,
        )
        self._state.agents[agent_id] = record
        self._persist()
        logger.info(
            "D6 registered agent '%s' from %s (max_retries=%d)",
            agent_id, directorate, max_retries,
        )
        return record

    # -------------------------------------------------------------------
    # Heartbeat
    # -------------------------------------------------------------------

    def record_heartbeat(self, agent_id: str) -> bool:
        """
        Record a heartbeat from an agent, confirming it's alive.
        Returns True if the agent is registered, False otherwise.
        """
        record = self._state.agents.get(agent_id)
        if record is None:
            logger.warning("D6 heartbeat from unknown agent '%s' — ignoring.", agent_id)
            return False

        record.last_heartbeat = datetime.now(timezone.utc)
        if record.health in (AgentHealth.DEGRADED,):
            record.health = AgentHealth.HEALTHY
            logger.info("D6 agent '%s' health restored to HEALTHY.", agent_id)

        return True

    # -------------------------------------------------------------------
    # Crash & Recovery
    # -------------------------------------------------------------------

    def report_crash(
        self,
        agent_id: str,
        error: str,
        state_snapshot: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Report an agent crash. D6 decides whether to attempt recovery
        or terminate the agent.

        Args:
            agent_id: The crashed agent's ID.
            error: Description of the crash.
            state_snapshot: Optional current state to checkpoint before recovery.

        Returns:
            Dict with recovery decision and details.
        """
        record = self._state.agents.get(agent_id)
        if record is None:
            return {"error": f"Agent '{agent_id}' not registered with D6."}

        now = datetime.now(timezone.utc)
        record.health = AgentHealth.CRASHED
        record.crash_count += 1
        record.last_crash = now
        record.last_crash_error = error
        self._state.total_crashes += 1

        logger.warning(
            "🔴 D6 CRASH REPORT | agent=%s | crash #%d/%d | error: %s",
            agent_id, record.crash_count, record.max_retries, error[:100],
        )

        # Save current state as checkpoint if provided
        if state_snapshot:
            cp = Checkpoint(
                checkpoint_id=f"crash_{agent_id}_{uuid4().hex[:8]}",
                agent_id=agent_id,
                directorate=record.directorate,
                state_data=state_snapshot,
                description=f"Pre-crash snapshot: {error[:100]}",
            )
            self._checkpoint_store.save(cp)

        # DECISION: Retry or Terminate?
        if record.crash_count <= record.max_retries:
            # Attempt recovery
            return self._attempt_recovery(record)
        else:
            # Max retries exhausted — TERMINATE
            return self._terminate_agent(record)

    def _attempt_recovery(self, record: AgentRecord) -> dict[str, Any]:
        """Attempt to recover an agent from its latest checkpoint."""
        record.health = AgentHealth.RECOVERING

        latest_cp = self._checkpoint_store.load_latest(record.agent_id)
        if latest_cp is None:
            logger.warning(
                "D6 no checkpoint found for '%s' — recovery without state.",
                record.agent_id,
            )
            record.health = AgentHealth.RECOVERED
            record.recovery_count += 1
            self._state.total_recoveries += 1
            self._persist()
            return {
                "action": "RECOVERED_NO_CHECKPOINT",
                "agent_id": record.agent_id,
                "crash_count": record.crash_count,
                "max_retries": record.max_retries,
                "checkpoint": None,
            }

        # Recovery with checkpoint
        record.health = AgentHealth.RECOVERED
        record.recovery_count += 1
        self._state.total_recoveries += 1
        self._persist()

        logger.info(
            "✅ D6 RECOVERED agent '%s' from checkpoint '%s' (crash %d/%d).",
            record.agent_id, latest_cp.checkpoint_id,
            record.crash_count, record.max_retries,
        )

        return {
            "action": "RECOVERED",
            "agent_id": record.agent_id,
            "crash_count": record.crash_count,
            "max_retries": record.max_retries,
            "checkpoint_id": latest_cp.checkpoint_id,
            "state_data": latest_cp.state_data,
        }

    def _terminate_agent(self, record: AgentRecord) -> dict[str, Any]:
        """
        Terminate an agent after max retries exhausted.
        Fires HALT exception and engages Kill Switch.
        """
        record.health = AgentHealth.TERMINATED
        self._persist()

        msg = (
            f"Agent '{record.agent_id}' ({record.directorate}) terminated after "
            f"{record.crash_count} crashes (max_retries={record.max_retries}). "
            f"Last error: {record.last_crash_error}"
        )
        logger.critical("🛑 D6 AGENT TERMINATED | %s", msg)

        # Fire HALT exception
        if self._exception_channel:
            self._exception_channel.fire_unrecoverable_failure(
                detail=f"Crash in {record.directorate}: {record.last_crash_error}",
                retries=record.max_retries,
            )

        # Engage Kill Switch — branch halt for the affected directorate
        if self._kill_switch:
            self._kill_switch.halt_branch(
                branch_id=record.directorate,
                reason=msg,
                source="D6_Supervision",
            )

        return {
            "action": "TERMINATED",
            "agent_id": record.agent_id,
            "directorate": record.directorate,
            "crash_count": record.crash_count,
            "reason": msg,
        }

    # -------------------------------------------------------------------
    # Checkpoint Management (Delegates to CheckpointStore)
    # -------------------------------------------------------------------

    def save_checkpoint(
        self,
        agent_id: str,
        state_data: dict[str, Any],
        description: str = "",
    ) -> str | None:
        """
        Save a checkpoint for an agent. Returns checkpoint_id or None.
        """
        record = self._state.agents.get(agent_id)
        if record is None:
            logger.warning("D6 checkpoint for unknown agent '%s' — ignoring.", agent_id)
            return None

        cp = Checkpoint(
            checkpoint_id=f"cp_{agent_id}_{uuid4().hex[:8]}",
            agent_id=agent_id,
            directorate=record.directorate,
            state_data=state_data,
            description=description,
        )
        cp_id = self._checkpoint_store.save(cp)

        # Prune old checkpoints (keep 5 most recent)
        self._checkpoint_store.delete_old(agent_id, keep=5)

        return cp_id

    # -------------------------------------------------------------------
    # Queries
    # -------------------------------------------------------------------

    def get_agent_status(self, agent_id: str) -> dict[str, Any] | None:
        """Get the status of a specific agent."""
        record = self._state.agents.get(agent_id)
        if record is None:
            return None
        return json.loads(record.model_dump_json())

    def get_all_statuses(self) -> list[dict[str, Any]]:
        """Get the status of all monitored agents."""
        return [
            json.loads(r.model_dump_json())
            for r in self._state.agents.values()
        ]

    def get_summary(self) -> dict[str, Any]:
        """Return D6 supervisor summary."""
        health_counts: dict[str, int] = {}
        for record in self._state.agents.values():
            health_counts[record.health.value] = health_counts.get(record.health.value, 0) + 1

        return {
            "tracked_agents": len(self._state.agents),
            "total_crashes": self._state.total_crashes,
            "total_recoveries": self._state.total_recoveries,
            "health_distribution": health_counts,
            "checkpoint_store": self._checkpoint_store.get_stats(),
        }
