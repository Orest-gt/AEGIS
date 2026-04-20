"""
D9 — Counterintelligence
========================
NEW ARCHITECTURE: Agent Team
The D9 Counterintelligence directorate now uses a team of agents coordinated by a Director Agent.
"""

import logging
from typing import Any

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D9_Counterintelligence.director_agent import DirectorAgent
from directorates.D9_Counterintelligence.role_templates import ROLE_TEMPLATES

logger = logging.getLogger("aegis.directorates.D9_Counterintelligence")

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
        
        logger.info("D9 Director Agent initialized with role templates")
    
    return _director_agent


def a2a_handler(assignment: dict[str, Any]) -> dict[str, Any]:
    """
    A2A entrypoint for D9.
    
    Delegates to the Director Agent which coordinates worker agents
    to execute the counterintelligence task.
    """
    return _handle_a2a_task(assignment)


def _handle_a2a_task(assignment: dict[str, Any]) -> dict[str, Any]:
    """
    A2A entrypoint for D9.
    
    Delegates to the Director Agent which coordinates worker agents
    to execute the counterintelligence task.
    """
    ta = TaskAssignment.model_validate(assignment)
    logger.info("D9 Counterintelligence received task from %s: %s", ta.assigned_by.value, ta.objective)
    
    try:
        # Get Director Agent and delegate task
        director = _get_director_agent()
        result = director.handle_task(ta)
        
        return result.model_dump(mode="json")
        
    except Exception as e:
        logger.error("D9 Director Agent failure: %s", e)
        
        # Fallback to simple error result
        tr = TaskResult(
            task_id=ta.task_id,
            source=DirectorateID.D9_COUNTERINTELLIGENCE,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )
        return tr.model_dump(mode="json")
