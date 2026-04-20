"""
D1 Role Templates
=================
Role templates and handlers for D1 worker agents.

Defines the standard roles for D1 Collection workers:
- searcher: Performs web search using DuckDuckGo
- scraper: Extracts content from URLs
"""

import logging
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from core.settings import settings
from directorates.D1_Collection.scraper import DDGScraper
from directorates.D1_Collection.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D1_Collection")


def searcher_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'searcher' role.
    
    Performs web search using DuckDuckGo to collect data based on the task objective.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with search results
    """
    logger.info(f"Searcher agent {agent.agent_id} executing search task: {task.task_id}")
    
    try:
        query = task.input_data.get("query") or task.objective
        
        if settings.MOCK_D1:
            # Mock mode for testing
            output = {
                "results": [
                    {
                        "title": f"[MOCK] Search result for: {query}",
                        "url": "https://aegis.internal/mock-result",
                        "snippet": "Synthetic search result for testing purposes."
                    }
                ],
                "count": 1,
                "engine": "DuckDuckGo (Mock)",
                "query": query
            }
            
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D1_COLLECTION,
                success=True,
                output=output,
                confidence=0.9
            )
        
        # Real search using DDGScraper
        scraper = DDGScraper()
        results = scraper.search(query, max_results=10)
        
        output = {
            "results": results,
            "count": len(results),
            "engine": "DuckDuckGo",
            "query": query
        }
        
        logger.info(f"Searcher agent {agent.agent_id} found {len(results)} results")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D1_COLLECTION,
            success=True,
            output=output,
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Searcher handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D1_COLLECTION,
            success=False,
            output={"error": str(e), "query": task.input_data.get("query", "")},
            confidence=0.0
        )


def scraper_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'scraper' role.
    
    Extracts content from URLs provided in the task input.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with scraped content
    """
    logger.info(f"Scraper agent {agent.agent_id} executing scrape task: {task.task_id}")
    
    try:
        urls = task.input_data.get("urls", [])
        
        if not urls:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D1_COLLECTION,
                success=False,
                output={"error": "No URLs provided for scraping"},
                confidence=0.0
            )
        
        # Extract content from URLs
        scraper = DDGScraper()
        scraped_data = []
        
        for url in urls:
            try:
                content = scraper.scrape(url)
                scraped_data.append({
                    "url": url,
                    "content": content,
                    "success": True
                })
            except Exception as e:
                scraped_data.append({
                    "url": url,
                    "content": None,
                    "success": False,
                    "error": str(e)
                })
        
        output = {
            "scraped_data": scraped_data,
            "total_urls": len(urls),
            "successful_scrapes": sum(1 for item in scraped_data if item["success"])
        }
        
        logger.info(f"Scraper agent {agent.agent_id} scraped {output['successful_scrapes']}/{len(urls)} URLs")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D1_COLLECTION,
            success=output["successful_scrapes"] > 0,
            output=output,
            confidence=output["successful_scrapes"] / len(urls) if urls else 0.0
        )
        
    except Exception as e:
        logger.error(f"Scraper handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D1_COLLECTION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def parser_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'parser' role.
    
    Parses and structures raw content into a standardized format.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with parsed data
    """
    logger.info(f"Parser agent {agent.agent_id} executing parse task: {task.task_id}")
    
    try:
        raw_data = task.input_data.get("raw_data", [])
        
        if not raw_data:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D1_COLLECTION,
                success=False,
                output={"error": "No raw data provided for parsing"},
                confidence=0.0
            )
        
        # Parse and structure the data
        parsed_data = []
        
        for item in raw_data:
            parsed_item = {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", item.get("snippet", "")),
                "metadata": {
                    "parsed_at": task.mission_id,
                    "source": "D1 Parser"
                }
            }
            parsed_data.append(parsed_item)
        
        output = {
            "parsed_data": parsed_data,
            "total_items": len(parsed_data)
        }
        
        logger.info(f"Parser agent {agent.agent_id} parsed {len(parsed_data)} items")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D1_COLLECTION,
            success=True,
            output=output,
            confidence=0.9
        )
        
    except Exception as e:
        logger.error(f"Parser handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D1_COLLECTION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "searcher": searcher_handler,
    "scraper": scraper_handler,
    "parser": parser_handler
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
