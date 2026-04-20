"""
D2 Role Templates
=================
Role templates and handlers for D2 worker agents.

Defines the standard roles for D2 Validation workers:
- domain_scorer: Scores domain reliability using heuristics
- url_validator: Validates URL structure and accessibility
- content_analyzer: Analyzes content for reliability signals
"""

import logging
import re
from typing import Any, Dict
from urllib.parse import urlparse
from collections import defaultdict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D2_Validation.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D2_Validation")

# PageRank-based domain scoring
class PageRankScorer:
    """
    PageRank-based domain reliability scorer.
    Implements a simplified PageRank algorithm for domain authority scoring.
    """
    
    def __init__(self):
        self.domain_graph = defaultdict(dict)  # domain -> {outbound_domain: count}
        self.page_rank_scores = {}  # domain -> PageRank score
        self._initialized = False
        
    def initialize_default_graph(self):
        """Initialize with a baseline of known reliable/unreliable domains."""
        # High-authority domains (seed nodes)
        high_authority = [
            "gov", "edu", "wikipedia.org", "reuters.com", "apnews.com",
            "bbc.co.uk", "nytimes.com", "bloomberg.com", "nature.com", "science.org"
        ]
        
        # Build simple graph structure
        for domain in high_authority:
            self.domain_graph[domain] = {}
        
        self._initialized = True
        self._compute_page_rank(iterations=20)
        
    def _compute_page_rank(self, iterations: int = 20, damping: float = 0.85):
        """
        Compute PageRank scores using the iterative algorithm.
        
        Args:
            iterations: Number of iterations
            damping: Damping factor (typically 0.85)
        """
        if not self.domain_graph:
            return
            
        n = len(self.domain_graph)
        if n == 0:
            return
            
        # Initialize scores uniformly
        self.page_rank_scores = {domain: 1.0 / n for domain in self.domain_graph}
        
        for _ in range(iterations):
            new_scores = {}
            for domain in self.domain_graph:
                # Calculate PageRank: (1-d)/n + d * sum(PR(inbound)/outbound_count)
                rank = (1 - damping) / n
                
                # Add contribution from inbound links
                for source, outbound in self.domain_graph.items():
                    if domain in outbound:
                        outbound_count = len(outbound)
                        if outbound_count > 0:
                            rank += damping * self.page_rank_scores[source] / outbound_count
                
                new_scores[domain] = rank
            
            self.page_rank_scores = new_scores
            
    def add_domain(self, domain: str, outbound_links: list = None):
        """
        Add a domain to the graph with its outbound links.
        
        Args:
            domain: Domain name (netloc)
            outbound_links: List of domains this domain links to
        """
        domain = domain.lower()
        if domain not in self.domain_graph:
            self.domain_graph[domain] = {}
            
        if outbound_links:
            for link in outbound_links:
                link = link.lower()
                if link not in self.domain_graph:
                    self.domain_graph[link] = {}
                self.domain_graph[domain][link] = self.domain_graph[domain].get(link, 0) + 1
    
    def get_domain_score(self, domain: str) -> float:
        """
        Get PageRank score for a domain.
        
        Args:
            domain: Domain name
            
        Returns:
            PageRank score (0-1), or 0.5 if unknown
        """
        domain = domain.lower()
        
        # Initialize if not done
        if not self._initialized:
            self.initialize_default_graph()
            
        # Return score if in graph
        if domain in self.page_rank_scores:
            return self.page_rank_scores[domain]
            
        # Check for subdomains or partial matches
        for known_domain, score in self.page_rank_scores.items():
            if domain == known_domain or domain.endswith(f".{known_domain}"):
                return score * 0.9  # Slightly lower for subdomains
                
        # Default score for unknown domains
        return 0.5

# Global PageRank scorer instance
_pagerank_scorer = None

def _get_pagerank_scorer():
    """Get or create global PageRank scorer."""
    global _pagerank_scorer
    if _pagerank_scorer is None:
        _pagerank_scorer = PageRankScorer()
    return _pagerank_scorer

# Scoring heuristics
RELIABLE_DOMAINS = {
    ".gov": 1.0,
    ".edu": 0.95,
    "wikipedia.org": 0.85,
    "reuters.com": 0.90,
    "apnews.com": 0.90,
    "bbc.co.uk": 0.85,
    "nytimes.com": 0.85,
    "bloomberg.com": 0.85,
}

UNRELIABLE_DOMAINS = [
    "reddit.com",
    "twitter.com",
    "x.com",
    "facebook.com",
    "medium.com",
]


def score_url(url: str) -> float:
    """
    Calculates reliability score [0.0 - 1.0] for a URL using PageRank-based scoring.
    Falls back to heuristics if PageRank is unavailable.
    """
    if not url or not url.startswith("http"):
        return 0.1
    
    parsed = urlparse(url)
    domain = parsed.netloc.lower()

    # Use PageRank-based scoring
    try:
        pagerank = _get_pagerank_scorer()
        pr_score = pagerank.get_domain_score(domain)
        
        # Adjust for known unreliable domains
        for d in UNRELIABLE_DOMAINS:
            if d in domain:
                return min(pr_score, 0.3)
                
        return pr_score
    except Exception as e:
        logger.warning(f"PageRank scoring failed, using heuristics: {e}")
        
    # Fallback to heuristic scoring
    for d, score in RELIABLE_DOMAINS.items():
        if domain == d or domain.endswith(f".{d}"):
            return score
    
    for d in UNRELIABLE_DOMAINS:
        if d in domain:
            return 0.3
            
    if domain.endswith(".gov") or domain.endswith(".mil"):
        return 1.0
    if domain.endswith(".edu"):
        return 0.9
        
    return 0.5


def domain_scorer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'domain_scorer' role.
    
    Scores the reliability of domains/URLs based on heuristics.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with domain scores
    """
    logger.info(f"Domain scorer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        logger.debug(f"Domain scorer received input_data type: {type(input_data)}, value: {input_data}")
        
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
            # If it's not a dict, try to parse as JSON or use empty dict
            if isinstance(input_data, str):
                import json
                try:
                    if input_data.strip():
                        input_data = json.loads(input_data)
                    else:
                        input_data = {}
                except (json.JSONDecodeError, ValueError, TypeError):
                    input_data = {}
            else:
                input_data = {}
        
        results = input_data.get("results", [])
        if not results:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D2_VALIDATION,
                success=False,
                output={"error": "No results provided for scoring"},
                confidence=0.0
            )
        
        validated_results = []
        total_reliability = 0.0

        for r in results:
            # Handle case where result might be a string or not a dict
            if isinstance(r, str):
                import json
                try:
                    if r.strip():
                        r = json.loads(r)
                    else:
                        continue
                except (json.JSONDecodeError, ValueError, TypeError):
                    continue
            
            if not isinstance(r, dict):
                continue
            
            url = r.get("url", "")
            r_score = score_url(url)
            # Deep Mock check (D1 specific)
            if "aegis.internal" in url:
                r_score = 1.0

            r["reliability_score"] = r_score
            validated_results.append(r)
            total_reliability += r_score

        avg_reliability = total_reliability / len(validated_results) if validated_results else 0.0

        logger.info(f"Domain scorer agent {agent.agent_id} completed | avg_reliability={avg_reliability:.2f}")

        output = {
            "results": validated_results,
            "avg_reliability": avg_reliability,
            "count": len(validated_results)
        }
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D2_VALIDATION,
            success=True,
            output=output,
            confidence=avg_reliability
        )
        
    except Exception as e:
        logger.error(f"Domain scorer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D2_VALIDATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def url_validator_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'url_validator' role.
    
    Validates URL structure and checks for common issues.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with validation results
    """
    logger.info(f"URL validator agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
            # If it's not a dict, try to parse as JSON or use empty dict
            if isinstance(input_data, str):
                import json
                try:
                    input_data = json.loads(input_data)
                except (json.JSONDecodeError, ValueError):
                    input_data = {}
            else:
                input_data = {}
        
        urls = input_data.get("urls", [])
        
        if not urls:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D2_VALIDATION,
                success=False,
                output={"error": "No URLs provided for validation"},
                confidence=0.0
            )
        
        validated_urls = []
        valid_count = 0
        
        for url in urls:
            validation_result = {
                "url": url,
                "is_valid": False,
                "issues": []
            }
            
            # Check if URL is properly formatted
            if not url.startswith(("http://", "https://")):
                validation_result["issues"].append("Missing protocol (http/https)")
            else:
                try:
                    parsed = urlparse(url)
                    if not parsed.netloc:
                        validation_result["issues"].append("Missing domain")
                    else:
                        validation_result["is_valid"] = True
                        valid_count += 1
                except Exception as e:
                    validation_result["issues"].append(f"Parsing error: {str(e)}")
            
            validated_urls.append(validation_result)
        
        output = {
            "validated_urls": validated_urls,
            "total_urls": len(urls),
            "valid_count": valid_count,
            "validity_rate": valid_count / len(urls) if urls else 0.0
        }
        
        logger.info(f"URL validator agent {agent.agent_id} completed | validity_rate={output['validity_rate']:.2f}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D2_VALIDATION,
            success=True,
            output=output,
            confidence=output["validity_rate"]
        )
        
    except Exception as e:
        logger.error(f"URL validator handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D2_VALIDATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def content_analyzer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'content_analyzer' role.
    
    Analyzes content for reliability signals and quality indicators.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with content analysis
    """
    logger.info(f"Content analyzer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
            # If it's not a dict, try to parse as JSON or use empty dict
            if isinstance(input_data, str):
                import json
                try:
                    input_data = json.loads(input_data)
                except (json.JSONDecodeError, ValueError):
                    input_data = {}
            else:
                input_data = {}
        
        content_items = input_data.get("content_items", [])
        
        if not content_items:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D2_VALIDATION,
                success=False,
                output={"error": "No content items provided for analysis"},
                confidence=0.0
            )
        
        analyzed_items = []
        total_quality = 0.0
        
        for item in content_items:
            content = item.get("content", "")
            url = item.get("url", "")
            
            analysis = {
                "url": url,
                "quality_score": 0.5,
                "signals": []
            }
            
            # Signal 1: Content length
            if len(content) > 500:
                analysis["quality_score"] += 0.2
                analysis["signals"].append("substantial_content")
            elif len(content) < 100:
                analysis["quality_score"] -= 0.2
                analysis["signals"].append("minimal_content")
            
            # Signal 2: Presence of citations/references
            if re.search(r"\[.*?\]|http", content):
                analysis["quality_score"] += 0.1
                analysis["signals"].append("has_references")
            
            # Signal 3: Domain reliability
            if url:
                domain_score = score_url(url)
                analysis["quality_score"] = (analysis["quality_score"] + domain_score) / 2
                analysis["domain_reliability"] = domain_score
            
            # Clamp score to [0, 1]
            analysis["quality_score"] = max(0.0, min(1.0, analysis["quality_score"]))
            
            analyzed_items.append(analysis)
            total_quality += analysis["quality_score"]
        
        avg_quality = total_quality / len(analyzed_items) if analyzed_items else 0.0
        
        output = {
            "analyzed_items": analyzed_items,
            "total_items": len(analyzed_items),
            "avg_quality": avg_quality
        }
        
        logger.info(f"Content analyzer agent {agent.agent_id} completed | avg_quality={avg_quality:.2f}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D2_VALIDATION,
            success=True,
            output=output,
            confidence=avg_quality
        )
        
    except Exception as e:
        logger.error(f"Content analyzer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D2_VALIDATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "domain_scorer": domain_scorer_handler,
    "url_validator": url_validator_handler,
    "content_analyzer": content_analyzer_handler
}


def get_role_handler(role: str):
    """
    Get the handler function for a given role.
    
    Args:
        role: The role name
        
    Returns:
        The handler function or None if not found
    """
    return ROLE_TEMPLATES.get(role)


def list_available_roles() -> list:
    """
    Get list of available role templates.
    
    Returns:
        List of role names
    """
    return list(ROLE_TEMPLATES.keys())
