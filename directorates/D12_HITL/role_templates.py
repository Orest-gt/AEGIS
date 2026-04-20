"""
D12 Role Templates
==================
Role templates and handlers for D12 worker agents.

Defines the standard roles for D12 HITL workers:
- approval_manager: Manages approval workflows
- pause_handler: Handles pause/resume operations
- escalation_coordinator: Coordinates escalation procedures
"""

import logging
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D12_HITL.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D12_HITL")


def approval_manager_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'approval_manager' role.
    
    Manages approval workflows for human-in-the-loop operations.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with approval management information
    """
    logger.info(f"Approval manager agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        approval_required = input_data.get("approval_required", False)
        
        # Stub approval management
        approval_result = {
            "approval_required": approval_required,
            "approval_status": "PENDING",
            "approval_id": f"approval_{task.task_id}"
        }
        
        logger.info(f"Approval manager agent {agent.agent_id} completed | status={approval_result['approval_status']}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D12_HITL,
            success=True,
            output={"approval_management": approval_result},
            confidence=0.85
        )
        
    except Exception as e:
        logger.error(f"Approval manager handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D12_HITL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def pause_handler_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'pause_handler' role.
    
    Handles pause/resume operations for missions.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with pause handling information
    """
    logger.info(f"Pause handler agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        action = input_data.get("action", "pause")
        
        # Stub pause handling
        pause_result = {
            "action": action,
            "status": "EXECUTED",
            "pause_id": f"pause_{task.task_id}"
        }
        
        logger.info(f"Pause handler agent {agent.agent_id} completed | action={action}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D12_HITL,
            success=True,
            output={"pause_handling": pause_result},
            confidence=0.9
        )
        
    except Exception as e:
        logger.error(f"Pause handler handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D12_HITL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def escalation_coordinator_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'escalation_coordinator' role.
    
    Coordinates escalation procedures for critical issues.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with escalation coordination information
    """
    logger.info(f"Escalation coordinator agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        severity = input_data.get("severity", "medium")
        
        # Stub escalation coordination
        escalation_result = {
            "severity": severity,
            "escalation_level": "LEVEL_1",
            "escalation_id": f"escalation_{task.task_id}"
        }
        
        logger.info(f"Escalation coordinator agent {agent.agent_id} completed | severity={severity}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D12_HITL,
            success=True,
            output={"escalation_coordination": escalation_result},
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Escalation coordinator handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D12_HITL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "approval_manager": approval_manager_handler,
    "pause_handler": pause_handler_handler,
    "escalation_coordinator": escalation_coordinator_handler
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
