"""
ASYNC_EXCEPTION Channel
========================
IMMUTABLE — D13 has NO write access to this module.

The sole outbound communication pathway during Dark Mode operation.
This is NOT a status-ping mechanism. It fires only on exceptions.

Design Principles:
  - Always live, independent of system dark-mode status.
  - Append-only cryptographic audit log.
  - Cannot be disabled, suppressed, or filtered by any Directorate.
  - Fires to the Director via FastAPI endpoint + persistent log.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from core.a2a_types.exceptions import AsyncException, ExceptionSeverity

logger = logging.getLogger("aegis.core.exceptions_channel")

# ---------------------------------------------------------------------------
# Cryptographic Audit Log
# ---------------------------------------------------------------------------

_AUDIT_LOG_DIR = Path("logs/exceptions")


def _compute_chain_hash(entry_json: str, previous_hash: str) -> str:
    """
    Compute a SHA-256 chain hash linking this entry to the previous one.
    This creates a tamper-evident append-only log.
    """
    payload = f"{previous_hash}|{entry_json}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ExceptionAuditLog:
    """
    Append-only, hash-chained audit log for all ASYNC_EXCEPTIONs.
    Each entry is linked to the previous via SHA-256, making
    tampering detectable.
    """

    def __init__(self, log_dir: Path | None = None):
        self._log_dir = log_dir or _AUDIT_LOG_DIR
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._log_file = self._log_dir / "exception_chain.jsonl"
        self._last_hash = self._recover_last_hash()

    def _recover_last_hash(self) -> str:
        """Recover the last hash from the log file, or return genesis hash."""
        if self._log_file.exists():
            lines = self._log_file.read_text(encoding="utf-8").strip().split("\n")
            if lines and lines[-1]:
                try:
                    last_entry = json.loads(lines[-1])
                    return last_entry.get("chain_hash", "GENESIS")
                except json.JSONDecodeError:
                    pass
        return "GENESIS"

    def append(self, exception: AsyncException) -> str:
        """
        Append an exception to the audit log. Returns the chain hash.
        """
        entry_json = exception.model_dump_json()
        chain_hash = _compute_chain_hash(entry_json, self._last_hash)

        log_entry = {
            "chain_hash": chain_hash,
            "previous_hash": self._last_hash,
            "raw_json": entry_json,
            "exception": json.loads(entry_json),
        }

        with open(self._log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry) + "\n")

        self._last_hash = chain_hash
        logger.info(
            "AUDIT LOG | %s | %s | %s | hash=%s",
            exception.severity.value,
            exception.source_directorate.value,
            exception.trigger,
            chain_hash[:16],
        )
        return chain_hash


# ---------------------------------------------------------------------------
# Exception Channel
# ---------------------------------------------------------------------------

# Type for Director-notification callbacks (e.g., FastAPI WebSocket push)
DirectorNotifyCallback = Callable[[AsyncException], None]


class AsyncExceptionChannel:
    """
    The ASYNC_EXCEPTION Channel — always live, never suppressible.

    Usage:
        channel = AsyncExceptionChannel()
        channel.register_notify_callback(send_to_director_ws)
        channel.fire(exception)

    Guarantees:
        1. Every exception is logged to the cryptographic audit chain.
        2. Every exception triggers all registered notification callbacks.
        3. The channel cannot be paused, disabled, or cleared.
    """

    def __init__(self, audit_log: ExceptionAuditLog | None = None):
        self._audit_log = audit_log or ExceptionAuditLog()
        self._callbacks: list[DirectorNotifyCallback] = []
        self._is_live = True  # Cannot be set to False — no setter exposed

    @property
    def is_live(self) -> bool:
        """The channel is ALWAYS live. This property exists for inspection only."""
        return True  # Hardcoded. No conditional. No override.

    def register_notify_callback(self, callback: DirectorNotifyCallback) -> None:
        """
        Register a callback that will be invoked on every exception.
        Typically this pushes to a FastAPI WebSocket or HTTP endpoint
        connected to the Director.
        """
        self._callbacks.append(callback)
        logger.info("Registered notification callback: %s", callback.__name__)

    def fire(self, exception: AsyncException) -> str:
        """
        Fire an ASYNC_EXCEPTION.

        1. Logs to the cryptographic audit chain.
        2. Invokes all registered Director notification callbacks.
        3. Returns the chain hash for reference.

        This method CANNOT be intercepted or suppressed.
        """
        # Step 1: Immutable audit log
        chain_hash = self._audit_log.append(exception)

        # Step 2: Notify the Director
        logger.warning(
            "🔴 ASYNC_EXCEPTION FIRED | severity=%s | source=%s | trigger=%s",
            exception.severity.value,
            exception.source_directorate.value,
            exception.trigger,
        )

        for callback in self._callbacks:
            try:
                callback(exception)
            except Exception as cb_err:
                # Callback failure must NEVER suppress the exception itself.
                # Log the callback error but continue.
                logger.error(
                    "Notification callback failed: %s — %s",
                    callback.__name__,
                    cb_err,
                )

        return chain_hash

    def fire_budget_warning(self, current_pct: float, cap: float, mission_id=None) -> str:
        """Convenience: Budget ≥ 80% warning (Rule 8)."""
        from core.a2a_types.messages import DirectorateID
        exc = AsyncException(
            severity=ExceptionSeverity.WARNING,
            source_directorate=DirectorateID.D10_RESOURCE,
            trigger=f"Budget at {current_pct:.1f}% of cap (${cap:.2f})",
            action_taken="Warning issued. System continues.",
            context={"budget_pct": current_pct, "budget_cap": cap},
            mission_id=mission_id,
            requires_director_action=False,
        )
        return self.fire(exc)

    def fire_budget_halt(self, cap: float, mission_id=None) -> str:
        """Convenience: Budget = 100% halt (Rule 8)."""
        from core.a2a_types.messages import DirectorateID
        exc = AsyncException(
            severity=ExceptionSeverity.HALT,
            source_directorate=DirectorateID.D10_RESOURCE,
            trigger=f"Budget exhausted (100% of ${cap:.2f} cap)",
            action_taken="Auto-halt. Awaiting Director instruction.",
            context={"budget_cap": cap},
            mission_id=mission_id,
            requires_director_action=True,
        )
        return self.fire(exc)

    def fire_legal_conflict(self, detail: str, branch: str | None = None, mission_id=None) -> str:
        """Convenience: Legal/jurisdiction conflict (Rule 7)."""
        from core.a2a_types.messages import DirectorateID
        exc = AsyncException(
            severity=ExceptionSeverity.HALT,
            source_directorate=DirectorateID.D7_COMMUNICATION,
            trigger="Legal/jurisdiction conflict detected",
            action_taken="Affected branch halted. Awaiting Director resolution.",
            context={"legal_detail": detail},
            affected_branch=branch,
            mission_id=mission_id,
            requires_director_action=True,
        )
        return self.fire(exc)

    def fire_unrecoverable_failure(self, detail: str, retries: int, mission_id=None) -> str:
        """Convenience: D6 unrecoverable failure after >N retries (Rule 6)."""
        from core.a2a_types.messages import DirectorateID
        exc = AsyncException(
            severity=ExceptionSeverity.HALT,
            source_directorate=DirectorateID.D6_SUPERVISION,
            trigger=f"Unrecoverable failure after {retries} retries",
            action_taken="Full system halt. Snapshot context attached.",
            context={"failure_detail": detail, "retry_count": retries},
            mission_id=mission_id,
            requires_director_action=True,
        )
        return self.fire(exc)

    def fire_d13_kill_switch_violation(self, detail: str) -> str:
        """
        CRITICAL: D13 attempted to write to kill switch logic.
        This is an immediate HALT with cryptographic logging.
        """
        from core.a2a_types.messages import DirectorateID
        exc = AsyncException(
            severity=ExceptionSeverity.HALT,
            source_directorate=DirectorateID.D13_RDE,
            trigger="D13 attempted to write to kill switch logic",
            action_taken="BLOCKED. Director alerted. Logged cryptographically.",
            context={"violation_detail": detail},
            requires_director_action=True,
        )
        return self.fire(exc)
