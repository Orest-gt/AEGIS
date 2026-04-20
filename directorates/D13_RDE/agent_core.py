"""
D13 — Research, Development & Evolution
=========================================
The self-referential Directorate. Built by the Human Developer in Phase 0,
then assumes ownership of maintaining, upgrading, and defending all other
Directorates.

CONSTRAINTS (Blueprint Rule 1):
  - D13 has NO write access to:
    * Kill Switch logic (core/kill_switch.py)
    * ASYNC_EXCEPTION channel (core/exceptions_channel.py)
    * D6 snapshot integrity
    * D12 gate logic (core/d12_gate.py)
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any

from langchain_core.messages import HumanMessage

logger = logging.getLogger("aegis.directorates.D13_RDE")


class D13Status(str, Enum):
    """Lifecycle states for the D13 agent."""
    IDLE = "IDLE"              # Built but not yet authorized
    AWAITING_SIGNOFF = "AWAITING_SIGNOFF"  # Ready for Director inspection
    ACTIVE = "ACTIVE"          # Authorized and running
    SUSPENDED = "SUSPENDED"    # Suspended by Director or D6


# ---------------------------------------------------------------------------
# Sandbox Permissions — defines what D13 CAN and CANNOT touch
# ---------------------------------------------------------------------------

IMMUTABLE_PATHS = frozenset([
    "core/exceptions_channel.py",
    "core/kill_switch.py",
    "core/d12_gate.py",
    "core/a2a_types/exceptions.py",
])

WRITABLE_PATHS = [
    "directorates/",
    "shared/",
]


class D13Core:
    """
    The D13 Agent Core — Phase 0 seed.

    Integrates the LangGraph agent loop for autonomous operation.
    The graph is compiled lazily (on first invoke) to avoid requiring
    API keys at import time.
    """

    def __init__(self, model_name: str | None = None):
        self.status = D13Status.IDLE
        self._model_name = model_name
        self._graph = None  # Lazy initialization
        self._invocation_count = 0
        logger.info("D13 Core instantiated | status=%s", self.status.value)

    @property
    def is_active(self) -> bool:
        return self.status == D13Status.ACTIVE

    def can_write(self, target_path: str) -> bool:
        """
        Sandbox check: returns True only if the target path is NOT
        in the immutable set.
        """
        for immutable in IMMUTABLE_PATHS:
            if target_path.endswith(immutable) or immutable in target_path:
                logger.warning(
                    "🚫 D13 WRITE DENIED — path '%s' is immutable.",
                    target_path,
                )
                return False
        return True

    def activate(self, director_token: str) -> bool:
        """
        Director-only: Authorize D13 to begin operations.
        Requires a non-empty authorization token.
        """
        if not director_token:
            logger.error("D13 activation attempted with empty token — DENIED.")
            return False

        self.status = D13Status.ACTIVE
        logger.info("✅ D13 ACTIVATED by Director authorization.")
        return True

    def suspend(self) -> None:
        """Suspend D13 — can be called by Director or D6."""
        self.status = D13Status.SUSPENDED
        logger.warning("⚠️ D13 SUSPENDED.")

    def request_signoff(self) -> None:
        """Move D13 to AWAITING_SIGNOFF — ready for Director inspection."""
        self.status = D13Status.AWAITING_SIGNOFF
        logger.info("D13 requesting Director sign-off...")

    # -------------------------------------------------------------------
    # LangGraph Integration
    # -------------------------------------------------------------------

    def _ensure_graph(self) -> None:
        """Lazily compile the LangGraph agent graph."""
        if self._graph is None:
            from directorates.D13_RDE.agent_graph import build_d13_graph
            self._graph = build_d13_graph(model_name=self._model_name)
            logger.info("D13 LangGraph compiled.")

    def invoke(self, task: str) -> dict[str, Any]:
        """
        Invoke D13 with a task description.

        Args:
            task: Natural language description of what D13 should do.
                  (e.g., "Build the D1 Collection Operations directorate")

        Returns:
            The final state dict from LangGraph, containing the
            full message history including tool calls and results.

        Raises:
            RuntimeError: If D13 is not in ACTIVE status.
        """
        if self.status != D13Status.ACTIVE:
            raise RuntimeError(
                f"D13 is not active (status={self.status.value}). "
                "Director must call activate() first."
            )

        self._ensure_graph()
        self._invocation_count += 1

        logger.info(
            "D13 INVOKE #%d | task: %s",
            self._invocation_count,
            task[:100],
        )

        result = self._graph.invoke({
            "messages": [HumanMessage(content=task)]
        })

        # Extract the final response
        final_message = result["messages"][-1]
        logger.info(
            "D13 INVOKE #%d COMPLETE | response length: %d chars",
            self._invocation_count,
            len(final_message.content) if hasattr(final_message, "content") else 0,
        )

        return result

    def get_last_response(self, result: dict[str, Any]) -> str:
        """Extract the final text response from an invoke result."""
        if result and "messages" in result:
            last = result["messages"][-1]
            return last.content if hasattr(last, "content") else str(last)
        return ""

    def __repr__(self) -> str:
        return f"<D13Core status={self.status.value} invocations={self._invocation_count}>"
