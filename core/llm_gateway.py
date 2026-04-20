"""
AEGIS Core — Unified LLM Gateway
==================================
Routes all prompt requests to either the Local (Ollama) or API (Groq) 
backend, automatically pulling the correct model string from the 
ModelRegistry based on the requested cognitive tier.
"""

import logging
import json
from typing import List, Dict, Any

from core.settings import settings
from core.exceptions_channel import AsyncException
from core.model_registry import registry, BackendType, ModelTier
from core.backends.ollama_backend import OllamaBackend
from core.backends.groq_backend import GroqBackend

logger = logging.getLogger("aegis.core.llm_gateway")


class LLMGateway:
    """Unified entry point for all LLM inference in AEGIS."""

    def __init__(self, exception_channel=None):
        self.exception_channel = exception_channel
        self.is_mock = settings.AEGIS_DEV_MOCK
        
        # Decide which backend to initialize
        self.backend_type = settings.LLM_BACKEND.lower()
        if self.backend_type == BackendType.LOCAL.value:
            self._backend = OllamaBackend(base_url=settings.OLLAMA_BASE_URL)
        elif self.backend_type == BackendType.API.value:
            if not settings.GROQ_API_KEY and not self.is_mock:
                self._trigger_halt_sync("GROQ_API_KEY is legally required when LLM_BACKEND=api but it is missing.")
            self._backend = GroqBackend(base_url=settings.GROQ_BASE_URL, api_key=settings.GROQ_API_KEY)
        else:
             self._trigger_halt_sync(f"Unknown LLM_BACKEND: {self.backend_type}. Allowed: 'local', 'api'.")

    async def chat(
        self, 
        messages: List[Dict[str, str]], 
        tier: ModelTier | str = ModelTier.MEDIUM,
        json_format: bool = False
    ) -> str:
        """
        Send a chat request through the active gateway.
        Automatically injects the correct model from the dynamic registry.
        """
        if self.is_mock:
            logger.info("LLMGateway (MOCK MODE): Returning simulated response (backend bypassed).")
            if json_format:
                # Provide a 3-step pipeline suitable for testing D1->D3->D4 handovers
                return json.dumps({
                    "scope_assessment": "Mock intelligence mission via LLMGateway",
                    "legal_rating": "GREEN",
                    "tasks": [
                        {"task_id": "t1", "title": "Collect", "target_directorate": "D1", "description": "Search for target", "priority": "NORMAL", "depends_on": []},
                        {"task_id": "t2", "title": "Analyze", "target_directorate": "D3", "description": "Synthesize results", "priority": "NORMAL", "depends_on": ["t1"]},
                        {"task_id": "t3", "title": "Store", "target_directorate": "D4", "description": "Persist intelligence", "priority": "NORMAL", "depends_on": ["t2"]}
                    ]
                })
            return f"MOCK GATEWAY [{tier}]: Acknowledged."

        # Dynamically lookup the model string from D13's registry
        try:
            model_string = registry.get_model(backend=self.backend_type, tier=tier)
            logger.debug(f"LLMGateway Routing: backend={self.backend_type}, tier={tier}, model={model_string}")
        except KeyError as e:
            await self._trigger_halt_async(f"Model lookup failed for backend {self.backend_type} / tier {tier}. Error: {e}")
            return ""

        # Send to concrete backend wrapper
        try:
            return await self._backend.chat(
                model=model_string,
                messages=messages,
                json_format=json_format
            )
        except Exception as e:
            # Any HTTPX or timeout error is treated as a severe system halo breach.
            error_msg = f"LLMGateway failed to connect to underlying '{self.backend_type}' engine: {e}"
            logger.error(error_msg)
            await self._trigger_halt_async(error_msg)
            return ""

    def _trigger_halt_sync(self, msg: str):
        logger.critical(f"GATEWAY HALT TRIGUERED: {msg}")
        exc = AsyncException(
            severity="HALT",
            source_directorate="D11", # Gateway traditionally lives under D11 strategic control
            trigger=msg,
            action_taken="Raised runtime error during LLMGateway init."
        )
        if self.exception_channel:
            self.exception_channel.fire(exc)
        raise RuntimeError(f"System HALTED: {msg}")

    async def _trigger_halt_async(self, msg: str):
        logger.critical(f"GATEWAY HALT TRIGUERED: {msg}")
        exc = AsyncException(
            severity="HALT",
            source_directorate="D11",
            trigger=msg,
            action_taken="Raised runtime error during LLMGateway execution."
        )
        if self.exception_channel:
            self.exception_channel.fire(exc)
        raise RuntimeError(f"System HALTED: {msg}")
