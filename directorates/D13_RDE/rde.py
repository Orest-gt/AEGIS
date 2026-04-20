"""
D13 — Research, Development & Evolution
======================================
NEW ARCHITECTURE: Agent Team
The D13 RDE directorate now uses a team of agents coordinated by a Director Agent.
"""

import logging
from typing import Any

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D13_RDE.director_agent import DirectorAgent
from directorates.D13_RDE.role_templates import ROLE_TEMPLATES

logger = logging.getLogger("aegis.directorates.D13_RDE")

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
        
        logger.info("D13 Director Agent initialized with role templates")
    
    return _director_agent


def _handle_a2a_task(assignment: dict[str, Any]) -> dict[str, Any]:
    """
    A2A entrypoint for D13.
    
    Delegates to the Director Agent which coordinates worker agents
    to execute the RDE task.
    """
    ta = TaskAssignment.model_validate(assignment)
    logger.info("D13 RDE received task from %s: %s", ta.assigned_by.value, ta.objective)
    
    try:
        # Get Director Agent and delegate task
        director = _get_director_agent()
        result = director.handle_task(ta)
        
        return result.model_dump(mode="json")
        
    except Exception as e:
        logger.error("D13 Director Agent failure: %s", e)
        
        # Fallback to simple error result
        tr = TaskResult(
            task_id=ta.task_id,
            source=DirectorateID.D13_RDE,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )
        return tr.model_dump(mode="json")
