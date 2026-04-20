"""
D3 — Analysis
===============
Extracts processed intelligence from raw collected data.

NEW ARCHITECTURE: Agent Team
The D3 Analysis directorate now uses a team of agents coordinated by a Director Agent.
"""

import logging
from typing import Any

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D3_Analysis.director_agent import DirectorAgent
from directorates.D3_Analysis.role_templates import ROLE_TEMPLATES

logger = logging.getLogger("aegis.directorates.D3_Analysis")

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
        
        logger.info("D3 Director Agent initialized with role templates")
    
    return _director_agent


def _handle_a2a_task(assignment: dict[str, Any]) -> dict[str, Any]:
    """
    A2A entrypoint for D3.
    
    Delegates to the Director Agent which coordinates worker agents
    to execute the analysis task.
    """
    ta = TaskAssignment.model_validate(assignment)
    logger.info("D3 Analysis received task from %s: %s", ta.assigned_by.value, ta.objective)
    
    try:
        # Get Director Agent and delegate task
        director = _get_director_agent()
        result = director.handle_task(ta)
        
        return result.model_dump(mode="json")
        
    except Exception as e:
        logger.error("D3 Director Agent failure: %s", e)
        
        # Fallback to simple error result
        tr = TaskResult(
            task_id=ta.task_id,
            source=DirectorateID.D3_ANALYSIS,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )
        return tr.model_dump(mode="json")
