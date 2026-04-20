"""
AEGIS Backend — Groq (API)
============================
Pure httpx wrapper for the Groq cloud API.
Uses the OpenAI-compatible /chat/completions endpoint.
Zero SDK dependencies.
"""

import logging
import httpx
from typing import List, Dict

logger = logging.getLogger("aegis.core.backends.groq")


class GroqBackend:
    """Routes chat completions to the Groq cloud API."""

    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url
        self.api_key = api_key

    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        json_format: bool = False,
    ) -> str:
        """
        POST to /chat/completions on the Groq API.
        Returns the raw assistant content string.
        """
        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.3,
        }
        if json_format:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
