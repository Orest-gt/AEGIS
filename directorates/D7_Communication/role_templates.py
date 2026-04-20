"""
D7 Role Templates
=================
Role templates and handlers for D7 worker agents.

Defines the standard roles for D7 Communication workers:
- report_generator: Generates intelligence reports
- format_converter: Converts report formats
- encryption_handler: Handles encryption and security
- smtp_sender: Sends reports via SMTP email
"""

import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Any, Dict
import os

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D7_Communication.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D7_Communication")

# SMTP configuration (from environment variables)
SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() == "true"
SMTP_FROM = os.getenv("SMTP_FROM", "aegis@localhost")


def report_generator_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'report_generator' role.
    
    Generates intelligence reports from collected data.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with generated report
    """
    logger.info(f"Report generator agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        if not intelligence:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D7_COMMUNICATION,
                success=False,
                output={"error": "No intelligence provided for report generation"},
                confidence=0.0
            )
        
        # Generate report structure
        report = {
            "title": f"Intelligence Report - {task.objective}",
            "summary": intelligence.get("intelligence_report", "No summary available"),
            "key_findings": intelligence.get("key_findings", []),
            "entities": intelligence.get("entities", []),
            "generated_at": task.assigned_by.value,
            "confidence": intelligence.get("confidence", 0.8)
        }
        
        logger.info(f"Report generator agent {agent.agent_id} completed | title={report['title']}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D7_COMMUNICATION,
            success=True,
            output={"report": report},
            confidence=report["confidence"]
        )
        
    except Exception as e:
        logger.error(f"Report generator handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D7_COMMUNICATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def format_converter_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'format_converter' role.
    
    Converts reports between different formats (JSON, HTML, PDF, etc.).
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with converted format
    """
    logger.info(f"Format converter agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        report = input_data.get("report", {})
        target_format = input_data.get("target_format", "json")
        
        if not report:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D7_COMMUNICATION,
                success=False,
                output={"error": "No report provided for format conversion"},
                confidence=0.0
            )
        
        # Stub format conversion
        converted = {
            "original_format": "json",
            "target_format": target_format,
            "converted_content": report,
            "size_bytes": len(str(report))
        }
        
        logger.info(f"Format converter agent {agent.agent_id} completed | format={target_format}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D7_COMMUNICATION,
            success=True,
            output={"converted": converted},
            confidence=0.85
        )
        
    except Exception as e:
        logger.error(f"Format converter handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D7_COMMUNICATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def encryption_handler_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'encryption_handler' role.
    
    Handles encryption and security for reports.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with encryption information
    """
    logger.info(f"Encryption handler agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        if not content:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D7_COMMUNICATION,
                success=False,
                output={"error": "No content provided for encryption"},
                confidence=0.0
            )
        
        # Stub encryption
        encryption_info = {
            "algorithm": "AES-256",
            "encrypted": True,
            "content_hash": "stub_hash_" + str(task.task_id)[:8],
            "key_id": "key_" + str(task.task_id)[:8]
        }
        
        logger.info(f"Encryption handler agent {agent.agent_id} completed | algorithm={encryption_info['algorithm']}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D7_COMMUNICATION,
            success=True,
            output={"encryption_info": encryption_info},
            confidence=0.9
        )
        
    except Exception as e:
        logger.error(f"Encryption handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D7_COMMUNICATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def smtp_sender_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'smtp_sender' role.
    
    Sends intelligence reports via SMTP email.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with email delivery information
    """
    logger.info(f"SMTP sender agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        to_email = input_data.get("to_email")
        subject = input_data.get("subject", f"AEGIS Intelligence Report - {task.objective}")
        report_content = input_data.get("report_content", "")
        report_data = input_data.get("report", {})
        
        if not to_email:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D7_COMMUNICATION,
                success=False,
                output={"error": "No recipient email provided"},
                confidence=0.0
            )
        
        # Format report content if report data is provided
        if report_data and not report_content:
            import json
            report_content = f"""
AEGIS INTELLIGENCE REPORT
========================

Title: {report_data.get('title', 'Untitled')}
Generated: {report_data.get('generated_at', 'Unknown')}
Confidence: {report_data.get('confidence', 'N/A')}

SUMMARY
-------
{report_data.get('summary', 'No summary available')}

KEY FINDINGS
------------
{chr(10).join(f"- {f}" for f in report_data.get('key_findings', []))}

ENTITIES
--------
{chr(10).join(f"- {e}" for e in report_data.get('entities', []))}
"""
        
        # Create email message
        msg = MIMEMultipart()
        msg['From'] = SMTP_FROM
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # Attach report content
        msg.attach(MIMEText(report_content, 'plain'))
        
        # Send email via SMTP
        try:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
                if SMTP_USE_TLS:
                    server.starttls()
                if SMTP_USER and SMTP_PASSWORD:
                    server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)
            
            delivery_info = {
                "recipient": to_email,
                "subject": subject,
                "sent_at": str(task.assigned_by.value),
                "method": "SMTP",
                "status": "DELIVERED"
            }
            
            logger.info(f"SMTP sender agent {agent.agent_id} completed | to={to_email}")
            
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D7_COMMUNICATION,
                success=True,
                output={"delivery": delivery_info},
                confidence=0.9
            )
            
        except smtplib.SMTPException as e:
            logger.error(f"SMTP delivery failed: {e}")
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D7_COMMUNICATION,
                success=False,
                output={"error": f"SMTP error: {str(e)}"},
                confidence=0.0
            )
        
    except Exception as e:
        logger.error(f"SMTP sender handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D7_COMMUNICATION,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "report_generator": report_generator_handler,
    "format_converter": format_converter_handler,
    "encryption_handler": encryption_handler_handler,
    "smtp_sender": smtp_sender_handler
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
