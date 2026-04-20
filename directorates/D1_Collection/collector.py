"""
D1 — Collection
=================
Acquires data from Surface Web, Deep Web, and Private Databases.
Implementation: DuckDuckGo Search + Custom Python Scraper.

NEW ARCHITECTURE: Agent Team
The D1 Collection directorate now uses a team of agents coordinated by a Director Agent.
"""

from __future__ import annotations
import logging
from typing import Any

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D1_Collection.director_agent import DirectorAgent
from directorates.D1_Collection.role_templates import ROLE_TEMPLATES

logger = logging.getLogger("aegis.directorates.D1_Collection")

# Singleton Director Agent instance
_director_agent: DirectorAgent | None = None


def _get_director_agent() -> DirectorAgent:
    """
    Get or create the singleton Director Agent instance.
    
    Returns:
        The Director Agent instance
    """
    global _director_agent
    
    if _director_agent is None:
        _director_agent = DirectorAgent()
        
        # Register all role templates
        for role_name, handler in ROLE_TEMPLATES.items():
            _director_agent.register_role_template(role_name, handler)
        
        logger.info("D1 Director Agent initialized with role templates")
    
    return _director_agent


def _handle_a2a_task(assignment: dict[str, Any]) -> dict[str, Any]:
    """
    A2A entrypoint for D1.
    
    Delegates to the Director Agent which coordinates worker agents
    to execute the collection task.
    """
    ta = TaskAssignment.model_validate(assignment)
    logger.info("D1 Collection received task from %s: %s", ta.assigned_by.value, ta.objective)
    
    try:
        # Get Director Agent and delegate task
        director = _get_director_agent()
        result = director.handle_task(ta)
        
        return result.model_dump(mode="json")
        
    except Exception as e:
        logger.error("D1 Director Agent failure: %s", e)
        
        # Fallback to simple error result
        tr = TaskResult(
            task_id=ta.task_id,
            source=DirectorateID.D1_COLLECTION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )
        return tr.model_dump(mode="json")
