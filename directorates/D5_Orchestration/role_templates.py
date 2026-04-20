"""
D5 Role Templates
=================
Role templates and handlers for D5 worker agents.

Defines the standard roles for D5 Orchestration workers:
- task_router: Routes tasks to appropriate directorates
- load_balancer: Balances workload across agents
- priority_manager: Manages task priority and execution order
"""

import logging
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D5_Orchestration.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D5_Orchestration")


def task_router_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'task_router' role.
    
    Routes tasks to appropriate directorates based on task type and objectives.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with routing information
    """
    logger.info(f"Task router agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        objective = task.objective.lower()
        
        # Determine routing based on objective
        routing_plan = []
        
        if "collect" in objective or "search" in objective:
            routing_plan.append({"directorate": "D1_Collection", "priority": "HIGH"})
        
        if "validate" in objective or "verify" in objective:
            routing_plan.append({"directorate": "D2_Validation", "priority": "MEDIUM"})
        
        if "analyze" in objective or "extract" in objective:
            routing_plan.append({"directorate": "D3_Analysis", "priority": "HIGH"})
        
        if "knowledge" in objective or "graph" in objective:
            routing_plan.append({"directorate": "D4_Knowledge", "priority": "MEDIUM"})
        
        # Default routing if no specific matches
        if not routing_plan:
            routing_plan.append({"directorate": "D3_Analysis", "priority": "MEDIUM"})
        
        logger.info(f"Task router agent {agent.agent_id} completed | routes={len(routing_plan)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=True,
            output={"routing_plan": routing_plan, "total_routes": len(routing_plan)},
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Task router handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def load_balancer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'load_balancer' role.
    
    Balances workload across agents and directorates.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with load balancing information
    """
    logger.info(f"Load balancer agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        # Stub load balancing logic
        load_status = {
            "current_load": 0.5,
            "available_capacity": 0.5,
            "recommended_distribution": {
                "D1_Collection": 0.2,
                "D2_Validation": 0.2,
                "D3_Analysis": 0.3,
                "D4_Knowledge": 0.3
            }
        }
        
        logger.info(f"Load balancer agent {agent.agent_id} completed | load={load_status['current_load']}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=True,
            output={"load_status": load_status},
            confidence=0.7
        )
        
    except Exception as e:
        logger.error(f"Load balancer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def priority_manager_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'priority_manager' role.
    
    Manages task priority and execution order.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with priority management information
    """
    logger.info(f"Priority manager agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        objective = task.objective.lower()
        
        # Determine priority based on objective
        priority = "MEDIUM"
        if "urgent" in objective or "critical" in objective:
            priority = "HIGH"
        elif "routine" in objective or "background" in objective:
            priority = "LOW"
        
        priority_info = {
            "assigned_priority": priority,
            "queue_position": 1,
            "estimated_wait_time": 0.0
        }
        
        logger.info(f"Priority manager agent {agent.agent_id} completed | priority={priority}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=True,
            output={"priority_info": priority_info},
            confidence=0.85
        )
        
    except Exception as e:
        logger.error(f"Priority manager handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D5_ORCHESTRATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "task_router": task_router_handler,
    "load_balancer": load_balancer_handler,
    "priority_manager": priority_manager_handler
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
