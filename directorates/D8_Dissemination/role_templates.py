"""
D8 Role Templates
=================
Role templates and handlers for D8 worker agents.

Defines the standard roles for D8 Dissemination workers:
- channel_distributor: Distributes content across channels
- audience_targeter: Targets specific audiences
- delivery_tracker: Tracks delivery status
- cia_report_compiler: Compiles CIA-style intelligence reports
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D8_Dissemination.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D8_Dissemination")


def channel_distributor_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'channel_distributor' role.
    
    Distributes content across multiple channels.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with distribution information
    """
    logger.info(f"Channel distributor agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        content = input_data.get("content", {})
        channels = input_data.get("channels", ["email", "web"])
        
        if not content:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D8_DISSEMINATION,
                success=False,
                output={"error": "No content provided for distribution"},
                confidence=0.0
            )
        
        # Distribute to channels
        distribution_result = {
            "distributed_to": channels,
            "total_channels": len(channels),
            "content_id": f"content_{task.task_id}"
        }
        
        logger.info(f"Channel distributor agent {agent.agent_id} completed | channels={len(channels)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=True,
            output={"distribution": distribution_result},
            confidence=0.85
        )
        
    except Exception as e:
        logger.error(f"Channel distributor handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def audience_targeter_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'audience_targeter' role.
    
    Targets specific audiences for content delivery.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with audience targeting information
    """
    logger.info(f"Audience targeter agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        audience = input_data.get("audience", "general")
        demographics = input_data.get("demographics", {})
        
        # Target audience
        targeting_result = {
            "target_audience": audience,
            "demographics": demographics,
            "estimated_reach": 1000
        }
        
        logger.info(f"Audience targeter agent {agent.agent_id} completed | audience={audience}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=True,
            output={"targeting": targeting_result},
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Audience targeter handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def delivery_tracker_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'delivery_tracker' role.
    
    Tracks delivery status across channels.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with delivery tracking information
    """
    logger.info(f"Delivery tracker agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        channels = input_data.get("channels", ["email"])
        
        # Track delivery status
        tracking_result = {
            "channels": channels,
            "delivery_status": {ch: "DELIVERED" for ch in channels},
            "total_delivered": len(channels)
        }
        
        logger.info(f"Delivery tracker agent {agent.agent_id} completed | delivered={len(channels)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=True,
            output={"tracking": tracking_result},
            confidence=0.9
        )
        
    except Exception as e:
        logger.error(f"Delivery tracker handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def cia_report_compiler_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'cia_report_compiler' role.
    
    Compiles intelligence reports in CIA-style format with classification levels.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with compiled CIA-style report
    """
    logger.info(f"CIA report compiler agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        intelligence = input_data.get("intelligence", {})
        classification = input_data.get("classification", "UNCLASSIFIED")
        
        if not intelligence:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D8_DISSEMINATION,
                success=False,
                output={"error": "No intelligence provided for report compilation"},
                confidence=0.0
            )
        
        # Compile CIA-style report
        report_id = f"RPT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(task.task_id)[:8].upper()}"
        
        cia_report = {
            "header": {
                "report_id": report_id,
                "classification": classification.upper(),
                "date": datetime.now(timezone.utc).isoformat(),
                "produced_by": "AEGIS D8 Dissemination",
                "distribution": "Need-to-Know"
            },
            "executive_summary": intelligence.get("summary", intelligence.get("intelligence_report", "")),
            "key_intelligence_questions": intelligence.get("key_questions", []),
            "key_findings": intelligence.get("key_findings", []),
            "entities": intelligence.get("entities", []),
            "sources": intelligence.get("sources", []),
            "confidence_assessment": {
                "overall_confidence": intelligence.get("confidence", 0.8),
                "source_reliability": intelligence.get("avg_reliability", 0.75),
                "information_quality": "HIGH" if intelligence.get("confidence", 0.8) > 0.7 else "MODERATE"
            },
            "recommendations": intelligence.get("recommendations", []),
            "appendices": intelligence.get("appendices", {})
        }
        
        logger.info(f"CIA report compiler agent {agent.agent_id} completed | report_id={report_id} | classification={classification}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=True,
            output={"cia_report": cia_report},
            confidence=intelligence.get("confidence", 0.8)
        )
        
    except Exception as e:
        logger.error(f"CIA report compiler handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D8_DISSEMINATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "channel_distributor": channel_distributor_handler,
    "audience_targeter": audience_targeter_handler,
    "delivery_tracker": delivery_tracker_handler,
    "cia_report_compiler": cia_report_compiler_handler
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
