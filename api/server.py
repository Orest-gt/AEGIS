"""
AEGIS API — Main Server
=========================
FastAPI application serving as the Director's interface to Project AEGIS.

Endpoints:
  - /exceptions/ws        → WebSocket: Real-time ASYNC_EXCEPTION stream
  - /exceptions/history   → GET: Audit log history
  - /exceptions/verify    → GET: Hash chain integrity check
  - /exceptions/fire      → POST: Manual exception fire (testing)
  - /kill-switch/status   → GET: System status
  - /kill-switch/halt     → POST: Full system halt
  - /kill-switch/resume   → POST: Director-authorized resume
  - /d12/status           → GET: Gate status + pending approvals
  - /d12/approve          → POST: Approve pending action
  - /d12/reject           → POST: Reject pending action
  - /d12/opt-out          → POST: Disable D12 (cryptographically logged)
  - /d12/opt-in           → POST: Re-enable D12
"""

from __future__ import annotations

import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.deps import get_exception_channel
from api.routers import d5, d6, d10, d11, d12, exceptions, kill_switch
from api.websocket_manager import get_ws_manager
from core import AEGIS_VERSION, BLUEPRINT_REVISION
from core.a2a_types.exceptions import AsyncException

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("aegis.api.server")

# ---------------------------------------------------------------------------
# FastAPI Application
# ---------------------------------------------------------------------------

from core.settings import settings

docs_kwargs = {}
if not settings.AEGIS_EXPOSE_API and not settings.AEGIS_DEV_MOCK:
    docs_kwargs["docs_url"] = None
    docs_kwargs["redoc_url"] = None

app = FastAPI(
    title="PROJECT AEGIS — Director Interface",
    description=(
        "Command & Control API for the AEGIS Autonomous Intelligence Agency. "
        "Provides real-time ASYNC_EXCEPTION notifications, Kill Switch control, "
        "and D12 Human-in-the-Loop gate management."
    ),
    version=AEGIS_VERSION,
    **docs_kwargs
)

# Allow Director to connect from any origin (dev mode — tighten for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Mount Routers
# ---------------------------------------------------------------------------

app.include_router(exceptions.router)
app.include_router(kill_switch.router)
app.include_router(d12.router)
app.include_router(d10.router)
app.include_router(d6.router)
app.include_router(d11.router)
app.include_router(d5.router)

# ---------------------------------------------------------------------------
# Wire ASYNC_EXCEPTION Channel → WebSocket broadcast
# ---------------------------------------------------------------------------


def _create_ws_notify_callback():
    """Creates the callback injected into the Exception Channel."""
    from api.deps import get_kill_switch
    
    def notify(exception: AsyncException) -> None:
        manager = get_ws_manager()
        data = {
            "type": "ASYNC_EXCEPTION",
            "payload": {
                "exception_id": str(exception.exception_id),
                "severity": exception.severity.value,
                "source_directorate": exception.source_directorate.value,
                "trigger": exception.trigger,
                "action_taken": exception.action_taken,
                "context": exception.context,
                "requires_director_action": exception.requires_director_action,
                "timestamp": exception.timestamp.isoformat(),
            },
        }
        # Schedule the async broadcast on the running event loop
        import asyncio
        import contextlib
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(manager.broadcast(data))
        except RuntimeError:
            with contextlib.suppress(Exception):
                asyncio.run(manager.broadcast(data))
                
    return notify



@app.on_event("startup")
async def startup():
    """Wire the ASYNC_EXCEPTION channel to the WebSocket manager on startup."""
    channel = get_exception_channel()
    channel.register_notify_callback(_create_ws_notify_callback())
    
    # Initialize Phase 2 Intelligence Directorates (Bind to D5 Orchestrator)
    from api.routers.d5 import _get_orchestrator
    from core.bootstrap import bootstrap_phase2_directorates
    registered = bootstrap_phase2_directorates(_get_orchestrator())
    
    logger.info("=" * 60)
    logger.info("  PROJECT AEGIS — Director Interface")
    logger.info("  Version: %s | Blueprint: %s", AEGIS_VERSION, BLUEPRINT_REVISION)
    logger.info("  ASYNC_EXCEPTION channel → WebSocket bridge: ACTIVE")
    logger.info("  Intelligence Directorates Online: %d", len(registered))
    if docs_kwargs.get("docs_url"):
        logger.info("  Docs: http://localhost:8000/docs")
    logger.info("=" * 60)


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------

@app.get("/", tags=["System"])
async def root():
    """System identity and status summary."""
    from api.deps import get_d12_gate, get_kill_switch

    ks = get_kill_switch()
    d12 = get_d12_gate()
    ws = get_ws_manager()

    return {
        "system": "PROJECT AEGIS",
        "version": AEGIS_VERSION,
        "blueprint_revision": BLUEPRINT_REVISION,
        "status": ks.status.value,
        "d12_enabled": d12.is_enabled,
        "director_connections": ws.connection_count,
        "async_exception_channel": "LIVE",
    }

def start_internal_server(host="127.0.0.1", port=8642):
    """
    Spawns the FastAPI application directly using uvicorn. 
    Used by the CLI to run the internal A2A backbone in a background thread 
    or when AEGIS is brought online explicitly.
    """
    import uvicorn
    import threading
    
    def run():
        # Hide standard uvicorn logs for cleaner console unless debugging
        uvicorn.run(app, host=host, port=port, log_level="warning")
        
    server_thread = threading.Thread(target=run, daemon=True)
    server_thread.start()
    return server_thread
