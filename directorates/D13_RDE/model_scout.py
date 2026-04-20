"""
D13 — Internal Model Scout
============================
Performs a web search to discover the current state-of-the-art
local and API LLM models for the 6 D5 cognitive tiers.
Updates the local ModelRegistry.
"""

import httpx
import json
import logging
from typing import Dict, Any

from core.llm_gateway import LLMGateway
from core.model_registry import registry, ModelTier

logger = logging.getLogger("aegis.directorates.D13_RDE.model_scout")


class ModelScout:
    """Discovers current optimal models via public web search."""

    def __init__(self, exception_channel=None):
        self.gateway = LLMGateway(exception_channel=exception_channel)

    async def refresh_registry(self) -> Dict[str, Dict[str, str]]:
        """
        Executes an OSINT search for current LLM leaderboards, parses
        the results using the local LLMGateway, and updates the registry.
        """
        logger.info("D13 Model Scout initiating OSINT search for current SOTA models.")
        
        if self.gateway.is_mock:
             logger.info("MOCK MODE: Skipping actual web search. Returning static mock registry update.")
             new_registry = {
                 "local": {
                     "very_low": "tinyllama-mock",
                     "low": "phi3:mini-mock",
                     "medium": "llama3-mock",
                     "high": "llama3:70b-mock",
                     "very_high": "deepseek-coder-v2-mock",
                     "ultra": "mixtral:8x22b-mock",
                 },
                 "api": {
                     "very_low": "gemma2-mock",
                     "low": "llama-3-8b-mock",
                     "medium": "llama-3-70b-mock",
                     "high": "deepseek-r1-mock",
                     "very_high": "llama-3.1-405b-mock",
                     "ultra": "gpt-6-mock"
                 }
             }
             registry.update_registry(new_registry)
             return new_registry

        # 1. Fetch search results (Simulated OSINT scrape using httpx)
        # To avoid DDG captchas or deep scraping mechanics in this module,
        # we pull a lightweight query. If it fails, we fall back.
        search_query = "current best open source llm models ollama groq leaderboard"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AEGIS_Scout/1.0"
        }
        
        from html.parser import HTMLParser
        
        class DDGParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.snippets = []
                self.in_snippet = False
            def handle_starttag(self, tag, attrs):
                if tag == "a":
                    for name, value in attrs:
                        if name == "class" and "result__snippet" in value:
                            self.in_snippet = True
            def handle_endtag(self, tag):
                if tag == "a":
                    self.in_snippet = False
            def handle_data(self, data):
                if self.in_snippet:
                    self.snippets.append(data)
                    
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get("https://html.duckduckgo.com/html/", params={"q": search_query}, headers=headers)
                resp.raise_for_status()
                
                parser = DDGParser()
                parser.feed(resp.text)
                scraped_text = "\n".join(parser.snippets)
        except Exception as e:
            logger.error(f"Search failed: {e}. Cannot refresh registry.")
            # We do NOT halt here, this is a soft failure.
            return registry._cache

        # 2. Parse exactly via LLM (using json mode)
        prompt = [
            {
                "role": "system",
                "content": (
                    "You are AEGIS D13 Model Scout. Extract the best model names from the search context "
                    "for both 'local' (Ollama compatible) and 'api' (Groq compatible) engines across exactly six tiers: "
                    "very_low, low, medium, high, very_high, ultra. "
                    "Output strict JSON conforming exactly to this structure:\n"
                    '{"local": {"very_low": "str", "low": "str", ...}, "api": {"very_low": "str", ...}}'
                )
            },
            {
                "role": "user",
                "content": f"Search context:\n{scraped_text}\nUpdate our registry based on this."
            }
        ]

        logger.info("D13 asking Intelligence Engine to parse search results into new registry...")
        
        # We use a HIGH tier model for parsing our own internal upgrades
        raw_json = await self.gateway.chat(prompt, tier=ModelTier.HIGH, json_format=True)
        
        try:
            new_registry = json.loads(raw_json)
            # Basic validation
            if "local" in new_registry and "api" in new_registry:
                registry.update_registry(new_registry)
                logger.info("ModelRegistry successfully updated from Web.")
                return new_registry
            else:
                raise ValueError("JSON missing 'local' or 'api' keys.")
        except Exception as e:
            logger.error(f"Failed to parse scouted models: {e}. Registry unchanged.")
            # Fallback to existing
            return registry._cache
