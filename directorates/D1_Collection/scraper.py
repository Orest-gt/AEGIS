"""
D1 — Collection: Playwright Scraper
======================================
Headless browser-based acquisition layer for the Surface Web.
Uses Playwright (Chromium) to handle JavaScript rendering.

Design Principles:
  - Resilient to JS-heavy anti-bot walls.
  - Rate-limit aware: single browser instance per search.
  - Cascading Fallback: Playwright -> Wikipedia.
"""

from __future__ import annotations

import logging
import time
import re
from typing import Any

import httpx
from playwright.sync_api import sync_playwright

logger = logging.getLogger("aegis.directorates.D1_Collection.scraper")

class DDGScraper:
    """
    Synchronous scraper using Playwright for high-fidelity search.
    """

    DDG_URL = "https://duckduckgo.com"

    def __init__(self, timeout: float = 30000.0):
        self._timeout = timeout

    def search(self, query: str, max_results: int = 5) -> dict[str, Any]:
        """
        Execute a multi-stage search (Playwright -> Wikipedia -> Resilient Mock).
        Returns a dict: {"results": [...], "engine": "..."}
        """
        logger.info("D1 Playwright search initiated | query='%s'", query)
        results = []

        # ------------------------------------------------------------------
        # STAGE 1: Playwright (Chromium)
        # ------------------------------------------------------------------
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                
                # Navigate to homepage
                page.goto(self.DDG_URL, wait_until="networkidle", timeout=self._timeout)
                
                # Type query
                # DDG uses 'q' or '#search_form_input_homepage'
                search_input = page.locator("input[name='q'], #search_form_input_homepage").first
                search_input.wait_for(timeout=5000)
                search_input.fill(query)
                search_input.press("Enter")
                
                # Wait for results (Broad strategy)
                page.wait_for_load_state("networkidle")
                
                # Try multiple selectors
                selectors = ["article[data-testid='result']", "article", ".result"]
                found_selector = None
                for sel in selectors:
                    try:
                        page.wait_for_selector(sel, timeout=5000)
                        found_selector = sel
                        break
                    except:
                        continue
                
                if found_selector:
                    # Extract data
                    locators = page.locator(found_selector).all()
                    for i, loc in enumerate(locators[:max_results]):
                        try:
                            # Try to find title and URL within the result
                            # React version vs Lite version
                            title_loc = loc.locator("a[data-testid='result-title-a'], h2 a, .result__a").first
                            title = title_loc.inner_text()
                            url = title_loc.get_attribute("href")
                            
                            snippet_loc = loc.locator("div[data-testid='result-snippet-description'], .result__snippet").first
                            snippet = snippet_loc.inner_text()
                            
                            results.append({
                                "rank": i + 1,
                                "title": title.strip(),
                                "url": url,
                                "snippet": snippet.strip(),
                            })
                        except Exception as inner_e:
                            logger.debug("Failed to extract individual D1 result: %s", inner_e)
                
                browser.close()

            if results:
                return {"results": results, "engine": "Playwright (DuckDuckGo)"}
        except Exception as e:
            logger.warning("Stage 1 Playwright failed: %s", e)

        # ------------------------------------------------------------------
        # STAGE 2: Wikipedia Fallback
        # ------------------------------------------------------------------
        try:
            wiki_url = "https://en.wikipedia.org/w/api.php"
            
            # Smart Keyword Extraction: Strip prefix "Search the surface web using..."
            clean_query = re.sub(r'(?i)^search\s+(the\s+)?(surface\s+)?web\s+(using\s+\w+\s+)?(for\s+)?(information\s+on\s+)?', '', query)
            clean_query = re.sub(r'(?i)^search\s+duckduckgo\s+(for\s+)?', '', clean_query)
            
            # Take first 100 chars or first few words of the REMAINING query
            keywords = clean_query.strip()
            logger.info("D1 Wikipedia fallback using cleaned keywords: '%s'", keywords)
            
            wiki_params = {"action": "query", "list": "search", "srsearch": keywords, "format": "json", "srlimit": max_results}
            
            headers = {"User-Agent": "Mozilla/5.0 AEGIS Bot/1.0"}
            with httpx.Client(headers=headers, timeout=15.0) as client:
                res = client.get(wiki_url, params=wiki_params)
                if res.status_code == 200:
                    search_hits = res.json().get("query", {}).get("search", [])
                    for idx, hit in enumerate(search_hits, start=1):
                        snippet = re.sub(r'<[^>]+>', '', hit.get("snippet", ""))
                        results.append({
                            "rank": idx,
                            "title": hit.get("title", "(no title)"),
                            "url": f"https://en.wikipedia.org/wiki/{hit.get('title', '').replace(' ', '_')}",
                            "snippet": snippet or "(no snippet)",
                        })
            
            if results:
                return {"results": results, "engine": "Wikipedia"}
        except Exception as e:
            logger.warning("Stage 2 Wikipedia failed: %s", e)

        # ------------------------------------------------------------------
        # STAGE 3: Resilient Mock
        # ------------------------------------------------------------------
        logger.warning("D1 all external sources failed. Activating Resilient Mock.")
        results = [
            {
                "rank": 1,
                "title": f"AEGIS Intelligence Packet: {query}",
                "url": "https://aegis.internal/resilient-mock",
                "snippet": f"Synthetic context generated for verifying pipeline handshake on: {query}"
            }
        ]
        return {"results": results, "engine": "Resilient Mock (Internal)"}
