"""
D11 Role Templates
==================
Role templates and handlers for D11 worker agents.

Defines the standard roles for D11 Command workers:
- mission_planner: Plans mission execution
- task_decomposer: Decomposes tasks into subtasks
- objective_analyzer: Analyzes mission objectives
"""

import logging
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D11_Command.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D11_Command")


def mission_planner_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'mission_planner' role.
    
    Plans mission execution strategy.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with mission plan
    """
    logger.info(f"Mission planner agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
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
        
        objective = task.objective
        
        # Stub mission planning
        mission_plan = {
            "objective": objective,
            "strategy": "sequential",
            "estimated_duration": "30 minutes",
            "resource_requirements": ["compute", "storage"]
        }
        
        logger.info(f"Mission planner agent {agent.agent_id} completed | objective={objective}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D11_COMMAND,
            success=True,
            output={"mission_plan": mission_plan},
            confidence=0.85
        )
        
    except Exception as e:
        logger.error(f"Mission planner handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D11_COMMAND,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def task_decomposer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'task_decomposer' role.
    
    Decomposes tasks into subtasks.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with decomposed tasks
    """
    logger.info(f"Task decomposer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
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
        
        objective = task.objective
        
        # Stub task decomposition
        subtasks = [
            {"id": "subtask_1", "description": "Initialize mission context"},
            {"id": "subtask_2", "description": "Execute primary objective"},
            {"id": "subtask_3", "description": "Finalize and report"}
        ]
        
        decomposition_result = {
            "subtasks": subtasks,
            "total_subtasks": len(subtasks)
        }
        
        logger.info(f"Task decomposer agent {agent.agent_id} completed | subtasks={len(subtasks)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D11_COMMAND,
            success=True,
            output={"task_decomposition": decomposition_result},
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Task decomposer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D11_COMMAND,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def objective_analyzer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'objective_analyzer' role.
    
    Analyzes mission objectives.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with objective analysis
    """
    logger.info(f"Objective analyzer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
        # Handle case where input_data might be a dict or need parsing
        input_data = task.input_data
        if not input_data:
            input_data = {}
        elif not isinstance(input_data, dict):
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
        
        objective = task.objective
        
        # Stub objective analysis
        analysis = {
            "objective": objective,
            "complexity": "medium",
            "estimated_effort": "moderate",
            "dependencies": []
        }
        
        logger.info(f"Objective analyzer agent {agent.agent_id} completed | complexity={analysis['complexity']}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D11_COMMAND,
            success=True,
            output={"objective_analysis": analysis},
            confidence=0.75
        )
        
    except Exception as e:
        logger.error(f"Objective analyzer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D11_COMMAND,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "mission_planner": mission_planner_handler,
    "task_decomposer": task_decomposer_handler,
    "objective_analyzer": objective_analyzer_handler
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
