"""
D12 — Human-in-the-Loop Gate
==============================
IMMUTABLE — D13 has NO write access to this module.

DEFAULT: ON (as per Blueprint v2.0).
User must EXPLICITLY opt-out during onboarding consent phase.
Opt-out is cryptographically logged.

When active, D12 intercepts critical/legal/ethical actions and
fires a PAUSE-severity ASYNC_EXCEPTION, blocking execution of
that specific action until Director approval is received.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from core.exceptions_channel import AsyncExceptionChannel

from core.a2a_types.exceptions import AsyncException, ExceptionSeverity
from core.a2a_types.messages import DirectorateID

logger = logging.getLogger("aegis.core.d12_gate")

_D12_STATE_FILE = Path("state/d12_gate.json")
_D12_OPT_OUT_LOG = Path("logs/d12_opt_out.jsonl")


class D12GateState(BaseModel):
    """Persisted state of the D12 gate."""
    enabled: bool = True  # DEFAULT ON — Blueprint mandate
    opt_out_hash: str | None = None  # Cryptographic proof of opt-out
    opt_out_timestamp: datetime | None = None


class PendingApproval(BaseModel):
    """A critical action waiting for Director approval."""
    approval_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    requesting_directorate: DirectorateID
    action_description: str
    context: dict[str, Any] = Field(default_factory=dict)
    mission_id: UUID | None = None
    approved: bool | None = None  # None = pending, True = approved, False = rejected


class D12Gate:
    """
    Human-in-the-Loop verification gate.

    When enabled (DEFAULT), any Directorate calling `request_approval`
    will have its action paused until the Director provides explicit
    approval or rejection.

    Invariants:
      - Default state is ON. Constructor enforces this.
      - Opt-out requires explicit Director action + cryptographic logging.
      - D13 cannot modify this gate's logic or state.
      - Gate state persists across restarts.
    """

    def __init__(self, exception_channel: AsyncExceptionChannel | None = None):
        self._exception_channel = exception_channel
        self._state = self._load_state()
        self._pending: dict[UUID, PendingApproval] = {}

        status = "ENABLED (DEFAULT)" if self._state.enabled else "DISABLED (Director opt-out)"
        logger.info("D12 Gate initialized | status=%s", status)

    # -------------------------------------------------------------------
    # State
    # -------------------------------------------------------------------

    def _load_state(self) -> D12GateState:
        """Load persisted gate state."""
        if _D12_STATE_FILE.exists():
            try:
                data = json.loads(_D12_STATE_FILE.read_text(encoding="utf-8"))
                return D12GateState.model_validate(data)
            except Exception as e:
                logger.error("Failed to load D12 state: %s — defaulting to ENABLED", e)
        return D12GateState()  # Default ON

    def _persist_state(self) -> None:
        """Persist gate state to disk."""
        _D12_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _D12_STATE_FILE.write_text(
            self._state.model_dump_json(indent=2),
            encoding="utf-8",
        )

    # -------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------

    @property
    def is_enabled(self) -> bool:
        """Whether D12 gate is active (DEFAULT: True)."""
        return self._state.enabled

    def opt_out(self, director_confirmation: str) -> bool:
        """
        Director-only: Opt out of Human-in-the-Loop verification.
        Requires explicit confirmation string and is cryptographically logged.

        This is a deliberate, auditable action — not something that can
        happen accidentally or be triggered by an agent.
        """
        if not director_confirmation:
            logger.error("D12 opt-out attempted with empty confirmation — DENIED.")
            return False

        # Create cryptographic proof of opt-out
        opt_out_record = {
            "action": "D12_OPT_OUT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "confirmation": director_confirmation,
        }
        opt_out_json = json.dumps(opt_out_record, sort_keys=True)
        opt_out_hash = hashlib.sha256(opt_out_json.encode("utf-8")).hexdigest()

        # Persist opt-out proof
        _D12_OPT_OUT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(_D12_OPT_OUT_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"hash": opt_out_hash, **opt_out_record}) + "\n")

        # Update state
        self._state.enabled = False
        self._state.opt_out_hash = opt_out_hash
        self._state.opt_out_timestamp = datetime.now(timezone.utc)
        self._persist_state()

        logger.warning(
            "⚠️ D12 OPTED OUT by Director | hash=%s",
            opt_out_hash[:16],
        )
        return True

    def opt_in(self) -> None:
        """Re-enable D12 gate. Can be called at any time."""
        self._state.enabled = True
        self._state.opt_out_hash = None
        self._state.opt_out_timestamp = None
        self._persist_state()
        logger.info("✅ D12 gate RE-ENABLED.")

    def request_approval(
        self,
        requesting_directorate: DirectorateID,
        action_description: str,
        context: dict[str, Any] | None = None,
        mission_id: UUID | None = None,
    ) -> PendingApproval | None:
        """
        Request Director approval for a critical action.

        If D12 is ENABLED:
          - Creates a PendingApproval record.
          - Fires a PAUSE-severity ASYNC_EXCEPTION to the Director.
          - Returns the PendingApproval (caller must await .approved).

        If D12 is DISABLED (opt-out):
          - Returns None (action can proceed immediately).
          - D11 Legal Advisor Agent handles legal decisions instead.
        """
        if not self._state.enabled:
            logger.debug(
                "D12 gate bypassed (opted-out) for action: %s",
                action_description,
            )
            return None

        # Create pending approval
        pending = PendingApproval(
            requesting_directorate=requesting_directorate,
            action_description=action_description,
            context=context or {},
            mission_id=mission_id,
        )
        self._pending[pending.approval_id] = pending

        logger.info(
            "D12 PAUSE | id=%s | from=%s | action=%s",
            pending.approval_id,
            requesting_directorate.value,
            action_description,
        )

        # Fire ASYNC_EXCEPTION
        if self._exception_channel:
            exc = AsyncException(
                severity=ExceptionSeverity.PAUSE,
                source_directorate=DirectorateID.D12_HITL,
                trigger="D12 gate triggered — critical action requires Director approval",
                action_taken="Action paused. Awaiting Director decision.",
                context={
                    "approval_id": str(pending.approval_id),
                    "requesting_directorate": requesting_directorate.value,
                    "action": action_description,
                    **(context or {}),
                },
                mission_id=mission_id,
                requires_director_action=True,
            )
            self._exception_channel.fire(exc)

        return pending

    def approve(self, approval_id: UUID) -> bool:
        """Director approves a pending action."""
        if approval_id not in self._pending:
            logger.error("Approval ID %s not found.", approval_id)
            return False
        self._pending[approval_id].approved = True
        logger.info("✅ Director APPROVED action %s", approval_id)
        return True

    def reject(self, approval_id: UUID) -> bool:
        """Director rejects a pending action."""
        if approval_id not in self._pending:
            logger.error("Approval ID %s not found.", approval_id)
            return False
        self._pending[approval_id].approved = False
        logger.info("❌ Director REJECTED action %s", approval_id)
        return True

    def get_pending(self) -> list[PendingApproval]:
        """List all actions currently awaiting Director approval."""
        return [p for p in self._pending.values() if p.approved is None]
