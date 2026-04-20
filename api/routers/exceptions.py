"""
AEGIS API — Exceptions Router
================================
Endpoints for the ASYNC_EXCEPTION channel:
  - WebSocket: Real-time exception stream to the Director
  - GET: Exception history from the audit log
  - POST: Manual exception fire (Director testing / simulation)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from api.deps import get_exception_channel
from api.websocket_manager import get_ws_manager
from core.a2a_types.exceptions import AsyncException, ExceptionSeverity
from core.a2a_types.messages import DirectorateID
from core.exceptions_channel import AsyncExceptionChannel

logger = logging.getLogger("aegis.api.routers.exceptions")

router = APIRouter(prefix="/exceptions", tags=["ASYNC_EXCEPTION Channel"])


# ---------------------------------------------------------------------------
# WebSocket — Real-time exception stream
# ---------------------------------------------------------------------------

@router.websocket("/ws")
async def exception_stream(websocket: WebSocket):
    """
    WebSocket endpoint: /exceptions/ws

    The Director connects here to receive real-time ASYNC_EXCEPTION
    notifications. This is the "always-live" channel described in the
    Blueprint. Multiple simultaneous connections are supported.

    Message format (JSON):
    {
        "type": "ASYNC_EXCEPTION",
        "payload": { ... AsyncException fields ... }
    }
    """
    manager = get_ws_manager()
    await manager.connect(websocket)
    logger.info("Director connected to ASYNC_EXCEPTION stream.")

    try:
        # Keep connection alive — listen for any Director commands
        while True:
            data = await websocket.receive_text()
            # Director can send heartbeat / acknowledgements
            if data == "ping":
                await websocket.send_json({"type": "pong"})
            else:
                logger.debug("Director message received: %s", data[:100])
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("Director disconnected from ASYNC_EXCEPTION stream.")


# ---------------------------------------------------------------------------
# REST — Exception history
# ---------------------------------------------------------------------------

@router.get("/history", summary="Get exception audit log history")
async def get_exception_history(
    limit: int = 50,
    severity: ExceptionSeverity | None = None,
) -> list[dict[str, Any]]:
    """
    Returns the most recent exceptions from the hash-chained audit log.
    Optionally filter by severity level.
    """
    log_file = Path("logs/exceptions/exception_chain.jsonl")
    if not log_file.exists():
        return []

    entries: list[dict[str, Any]] = []
    lines = log_file.read_text(encoding="utf-8").strip().split("\n")

    for line in reversed(lines):
        if not line:
            continue
        try:
            entry = json.loads(line)
            if severity and entry.get("exception", {}).get("severity") != severity.value:
                continue
            entries.append(entry)
            if len(entries) >= limit:
                break
        except json.JSONDecodeError:
            continue

    return entries


@router.get("/verify", summary="Verify audit log integrity")
async def verify_audit_integrity() -> dict[str, Any]:
    """
    Verify the SHA-256 hash chain integrity of the exception audit log.
    Returns chain status and any detected tampering.
    """
    import hashlib

    log_file = Path("logs/exceptions/exception_chain.jsonl")
    if not log_file.exists():
        return {"status": "EMPTY", "entries": 0, "valid": True}

    lines = log_file.read_text(encoding="utf-8").strip().split("\n")
    entries_checked = 0
    expected_prev = "GENESIS"
    tampered_entries: list[int] = []

    for i, line in enumerate(lines):
        if not line:
            continue
        try:
            entry = json.loads(line)
            prev_hash = entry.get("previous_hash", "")
            chain_hash = entry.get("chain_hash", "")
            # Use the stored raw_json (exact Pydantic serialization) for hash verification.
            # Falling back to json.dumps of the exception dict for legacy entries.
            raw_json = entry.get("raw_json") or json.dumps(entry.get("exception", {}), separators=(",", ":"))

            # Verify previous hash link
            if prev_hash != expected_prev:
                tampered_entries.append(i)

            # Verify chain hash computation
            payload = f"{prev_hash}|{raw_json}"
            computed = hashlib.sha256(payload.encode("utf-8")).hexdigest()
            if computed != chain_hash:
                tampered_entries.append(i)

            expected_prev = chain_hash
            entries_checked += 1
        except json.JSONDecodeError:
            tampered_entries.append(i)

    return {
        "status": "VALID" if not tampered_entries else "TAMPERED",
        "entries": entries_checked,
        "valid": len(tampered_entries) == 0,
        "tampered_indices": tampered_entries,
    }


# ---------------------------------------------------------------------------
# REST — Manual exception fire (testing)
# ---------------------------------------------------------------------------

class ManualExceptionRequest(BaseModel):
    """Request body for manually firing an exception (Director testing)."""
    severity: ExceptionSeverity
    source_directorate: DirectorateID
    trigger: str
    action_taken: str = "Manually fired by Director."
    context: dict[str, Any] = Field(default_factory=dict)


@router.post("/fire", summary="Manually fire an exception (Director only)")
async def fire_manual_exception(
    req: ManualExceptionRequest,
    channel: AsyncExceptionChannel = Depends(get_exception_channel),
) -> dict[str, str]:
    """
    Director-only: Manually fire an ASYNC_EXCEPTION for testing or
    simulation purposes. The exception is logged and broadcast normally.
    """
    exc = AsyncException(
        severity=req.severity,
        source_directorate=req.source_directorate,
        trigger=req.trigger,
        action_taken=req.action_taken,
        context=req.context,
    )
    chain_hash = channel.fire(exc)

    # Broadcast to WebSocket clients
    manager = get_ws_manager()
    await manager.broadcast({
        "type": "ASYNC_EXCEPTION",
        "payload": json.loads(exc.model_dump_json()),
    })

    return {"status": "fired", "chain_hash": chain_hash}
