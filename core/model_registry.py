"""
AEGIS Core — Dynamic Tier Model Registry
==========================================
Manages the active LLM models allocated to each of the six cognitive tiers.
Supports dual backends (Ollama and Groq).
"""

import json
import logging
from enum import Enum
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger("aegis.core.model_registry")

_REGISTRY_FILE = Path("state/model_registry.json")


class ModelTier(str, Enum):
    VERY_LOW = "very_low"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"
    ULTRA = "ultra"


class BackendType(str, Enum):
    LOCAL = "local"
    API = "api"


_DEFAULT_REGISTRY = {
    "local": {
        "very_low": "tinyllama",
        "low": "phi3:mini",
        "medium": "llama3",
        "high": "llama3:70b",
        "very_high": "deepseek-coder-v2",
        "ultra": "mixtral:8x22b",
    },
    "api": {
        "very_low": "gemma2-9b-it",
        "low": "llama-3.1-8b-instant",
        "medium": "llama-3.3-70b-versatile",
        "high": "deepseek-r1-distill-llama-70b",
        "very_high": "llama-3.1-405b-reasoning",
        "ultra": "meta-llama/llama-4-maverick-17b-128e", # Placeholder for futuristic
    }
}


class ModelRegistry:
    """Manages LLM allocations based on tier and backend."""

    def __init__(self):
        self._cache: Dict[str, Dict[str, str]] = {}
        self._load_or_initialize()

    def _load_or_initialize(self) -> None:
        """Loads from state/model_registry.json or initializes defaults."""
        if _REGISTRY_FILE.exists():
            try:
                self._cache = json.loads(_REGISTRY_FILE.read_text(encoding="utf-8"))
                logger.info("ModelRegistry loaded from %s", _REGISTRY_FILE)
            except Exception as e:
                logger.error("Failed to load model registry, resetting to defaults. Error: %s", e)
                self._cache = dict(_DEFAULT_REGISTRY)
                self._save()
        else:
            self._cache = dict(_DEFAULT_REGISTRY)
            self._save()

    def _save(self) -> None:
        """Persist current registry state to disk."""
        _REGISTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
        _REGISTRY_FILE.write_text(json.dumps(self._cache, indent=2), encoding="utf-8")
        logger.debug("ModelRegistry state persisted to disk.")

    def get_model(self, backend: BackendType | str, tier: ModelTier | str) -> str:
        """Retrieve the exact model name for a given backend and tier."""
        backend_key = backend.value if isinstance(backend, BackendType) else backend
        tier_key = tier.value if isinstance(tier, ModelTier) else tier

        if backend_key not in self._cache:
            raise KeyError(f"Unknown LLM backend: {backend_key}")
            
        if tier_key not in self._cache[backend_key]:
            raise KeyError(f"Unknown tier '{tier_key}' in backend '{backend_key}'")

        return self._cache[backend_key][tier_key]

    def update_registry(self, new_registry: Dict[str, Dict[str, str]]) -> None:
        """Update the entire registry in-memory and write to disk."""
        self._cache.update(new_registry)
        self._save()
        logger.info("ModelRegistry fully updated and persisted.")
        
# Singleton instance
registry = ModelRegistry()
