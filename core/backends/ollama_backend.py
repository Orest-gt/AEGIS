"""
AEGIS Backend — Ollama (Local)
================================
Pure httpx wrapper for the local Ollama REST API.
Supports text, vision (LLaVA, Qwen3-VL), and streaming.
"""

import logging
import httpx
from typing import List, Dict, Optional, AsyncIterator
from pathlib import Path

from core.utils.retry import retry
from core.settings import settings

logger = logging.getLogger("aegis.core.backends.ollama")


class OllamaBackend:
    """Routes chat completions to a local Ollama daemon."""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url
        self.timeout = 300.0  # 5 minutes for large models

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(httpx.RequestError, httpx.TimeoutException, httpx.HTTPStatusError))
    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        json_format: bool = False,
        images: Optional[List[str]] = None,
        stream: bool = False,
    ) -> str:
        """
        POST to /api/chat on the local Ollama instance.
        
        Args:
            model: Model name (e.g., "llama3.3", "llava", "deepseek-r1")
            messages: Chat messages in OpenAI format
            json_format: Force JSON output
            images: List of image paths for vision models
            stream: Enable streaming response
            
        Returns:
            The assistant's response content
        """
        # Mock mode: return mock response without calling Ollama
        if settings.AEGIS_DEV_MOCK:
            logger.warning("OllamaBackend: Using mock response (AEGIS_DEV_MOCK enabled)")
            if json_format:
                import json
                return json.dumps({
                    "response": "Mock LLM response",
                    "confidence": 0.8,
                    "truth_score": 0.7,
                    "evidence_quality": "MODERATE",
                    "source_credibility": 0.75,
                    "logical_consistency": 0.8,
                    "bias_detected": False,
                })
            return "Mock LLM response"
        
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
        }
        
        if json_format:
            payload["format"] = "json"
            
        if images:
            # Load images for vision models
            image_data = []
            for img_path in images:
                path = Path(img_path)
                if path.exists():
                    image_data.append(path.read_bytes())
            if image_data:
                payload["images"] = image_data

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/api/chat", json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            return data["message"]["content"]

    async def chat_stream(
        self,
        model: str,
        messages: List[Dict[str, str]],
        images: Optional[List[str]] = None,
    ) -> AsyncIterator[str]:
        """
        Stream chat completions from Ollama.
        
        Args:
            model: Model name
            messages: Chat messages
            images: Optional image paths for vision models
            
        Yields:
            Content chunks as they arrive
        """
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
        }
        
        if images:
            image_data = []
            for img_path in images:
                path = Path(img_path)
                if path.exists():
                    image_data.append(path.read_bytes())
            if image_data:
                payload["images"] = image_data

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST", f"{self.base_url}/api/chat", json=payload
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line:
                        import json
                        try:
                            data = json.loads(line)
                            if "message" in data and "content" in data["message"]:
                                yield data["message"]["content"]
                        except json.JSONDecodeError:
                            continue

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(httpx.RequestError, httpx.TimeoutException, httpx.HTTPStatusError))
    async def generate(
        self,
        model: str,
        prompt: str,
        system: Optional[str] = None,
        images: Optional[List[str]] = None,
    ) -> str:
        """
        Generate completion using /api/generate endpoint.
        
        Args:
            model: Model name
            prompt: User prompt
            system: Optional system prompt
            images: Optional image paths for vision models
            
        Returns:
            Generated text
        """
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
        }
        
        if system:
            payload["system"] = system
            
        if images:
            image_data = []
            for img_path in images:
                path = Path(img_path)
                if path.exists():
                    image_data.append(path.read_bytes())
            if image_data:
                payload["images"] = image_data

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/api/generate", json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            return data["response"]

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(httpx.RequestError, httpx.TimeoutException, httpx.HTTPStatusError))
    async def list_models(self) -> List[Dict[str, str]]:
        """List available models from Ollama."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(f"{self.base_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            return data.get("models", [])

    @retry(max_attempts=3, delay=1.0, backoff=2.0, exceptions=(httpx.RequestError, httpx.TimeoutException, httpx.HTTPStatusError))
    async def pull_model(self, model: str) -> bool:
        """
        Pull a model from Ollama library.
        
        Args:
            model: Model name to pull
            
        Returns:
            True if successful
        """
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/api/pull", json={"name": model}
            )
            resp.raise_for_status()
            return True
