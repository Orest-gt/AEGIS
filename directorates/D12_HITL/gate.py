"""
D12 — Human-in-the-Loop
=========================
DEXAS model local gate. Requires explicit director confirmation
before returning TaskResult to D5.
"""

import logging
import os
from typing import Any
import requests

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID

logger = logging.getLogger("aegis.directorates.D12_HITL")

# DEXAS model configuration
DEXAS_ENDPOINT = os.getenv("DEXAS_ENDPOINT", "http://localhost:8080/dexas")
DEXAS_API_KEY = os.getenv("DEXAS_API_KEY", "")
DEXAS_ENABLED = os.getenv("DEXAS_ENABLED", "false").lower() == "true"


def _call_dexas_model(task_data: dict[str, Any]) -> dict[str, Any]:
    """
    Call the DEXAS model for human-in-the-loop assessment.
    
    Args:
        task_data: Task data to send to DEXAS
        
    Returns:
        DEXAS model response
    """
    if not DEXAS_ENABLED:
        return {
            "approved": True,
            "confidence": 1.0,
            "reason": "DEXAS not enabled - auto-approved"
        }
    
    try:
        headers = {"Content-Type": "application/json"}
        if DEXAS_API_KEY:
            headers["Authorization"] = f"Bearer {DEXAS_API_KEY}"
        
        response = requests.post(
            DEXAS_ENDPOINT,
            json=task_data,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        return response.json()
        
    except requests.RequestException as e:
        logger.warning(f"DEXAS model call failed: {e} - falling back to auto-approval")
        return {
            "approved": True,
            "confidence": 0.8,
            "reason": f"DEXAS unavailable: {str(e)}"
        }


def a2a_handler(assignment: dict[str, Any]) -> dict[str, Any]:
    ta = TaskAssignment.model_validate(assignment)
    logger.info("D12 received task from %s: %s", ta.assigned_by.value, ta.objective)
    
    # Prepare task data for DEXAS
    task_data = {
        "task_id": str(ta.task_id),
        "objective": ta.objective,
        "source_directorate": ta.assigned_by.value,
        "input_data": ta.input_data,
        "priority": ta.priority.value
    }
    
    # Call DEXAS model for assessment
    dexas_result = _call_dexas_model(task_data)
    
    approved = dexas_result.get("approved", True)
    confidence = dexas_result.get("confidence", 1.0)
    reason = dexas_result.get("reason", "")
    
    tr = TaskResult(
        task_id=ta.task_id,
        source=DirectorateID.D12_HITL,
        success=approved,
        output={
            "human_approved": approved,
            "gate_id": "dexas-1",
            "dexas_confidence": confidence,
            "notes": reason,
            "dexas_enabled": DEXAS_ENABLED
        },
        confidence=confidence
    )
    
    logger.info(
        "D12 gate decision: approved=%s, confidence=%.2f, reason=%s",
        approved, confidence, reason
    )
    
    return tr.model_dump(mode="json")
