"""
AEGIS API — Dependency Injection
==================================
Singleton instances of core security components.
All FastAPI routers share these instances via dependency injection.

This module is the ONLY place where core components are instantiated.
"""

from __future__ import annotations

from core.d12_gate import D12Gate
from core.exceptions_channel import AsyncExceptionChannel, ExceptionAuditLog
from core.kill_switch import KillSwitch

# ---------------------------------------------------------------------------
# Singleton Instances — created once at import time
# ---------------------------------------------------------------------------

_audit_log = ExceptionAuditLog()
_exception_channel = AsyncExceptionChannel(audit_log=_audit_log)
_kill_switch = KillSwitch(exception_channel=_exception_channel)
_d12_gate = D12Gate(exception_channel=_exception_channel)


def get_exception_channel() -> AsyncExceptionChannel:
    """FastAPI dependency: returns the singleton ASYNC_EXCEPTION channel."""
    return _exception_channel


def get_kill_switch() -> KillSwitch:
    """FastAPI dependency: returns the singleton Kill Switch."""
    return _kill_switch


def get_d12_gate() -> D12Gate:
    """FastAPI dependency: returns the singleton D12 Gate."""
    return _d12_gate


def get_audit_log() -> ExceptionAuditLog:
    """FastAPI dependency: returns the singleton audit log."""
    return _audit_log


# ---------------------------------------------------------------------------
# Kill Switch HALT Bridge — registered at import time (not startup)
# This guarantees the bridge fires in all environments including TestClient.
# ---------------------------------------------------------------------------

def _kill_switch_halt_bridge(exception) -> None:
    """Automatically escalate HALT exceptions to the KillSwitch."""
    from core.a2a_types.exceptions import ExceptionSeverity
    severity = getattr(exception.severity, 'value', exception.severity)
    source = getattr(exception.source_directorate, 'value', exception.source_directorate)
    if severity == "HALT":
        _kill_switch.halt_system(reason=exception.trigger, source=source)
    elif severity == "PARTIAL_HALT":
        _kill_switch.halt_branch(
            branch_id=source,
            reason=exception.trigger,
            source="ExceptionChannel Auto-Router"
        )

_exception_channel.register_notify_callback(_kill_switch_halt_bridge)
