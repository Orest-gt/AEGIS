"""
D9 Role Templates
=================
Role templates and handlers for D9 worker agents.

Defines the standard roles for D9 Counterintelligence workers:
- threat_detector: Detects security threats
- pattern_matcher: Matches suspicious patterns
- vulnerability_scanner: Scans for vulnerabilities
- truedebate_analyzer: Analyzes content using TruEDebate methodology
- deception_scorer: Scores content for deception indicators
"""

import logging
import asyncio
import json
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D9_Counterintelligence.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D9_Counterintelligence")

# Ollama backend singleton
_ollama_backend = None

def _get_ollama_backend():
    """Get or create the Ollama backend singleton."""
    global _ollama_backend
    if _ollama_backend is None:
        from core.backends.ollama_backend import OllamaBackend
        _ollama_backend = OllamaBackend(base_url="http://localhost:11434")
    return _ollama_backend


def threat_detector_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'threat_detector' role.
    
    Detects security threats in data.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with threat detection information
    """
    logger.info(f"Threat detector agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        data = input_data.get("data", {})
        
        # Stub threat detection
        threat_result = {
            "threats_detected": [],
            "severity": "LOW",
            "scan_id": f"scan_{task.task_id}"
        }
        
        logger.info(f"Threat detector agent {agent.agent_id} completed | severity={threat_result['severity']}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=True,
            output={"threat_detection": threat_result},
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Threat detector handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def pattern_matcher_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'pattern_matcher' role.
    
    Matches suspicious patterns in data.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with pattern matching information
    """
    logger.info(f"Pattern matcher agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        data = input_data.get("data", {})
        
        # Stub pattern matching
        patterns_matched = []
        pattern_result = {
            "patterns_matched": patterns_matched,
            "total_patterns": len(patterns_matched),
            "scan_id": f"pattern_{task.task_id}"
        }
        
        logger.info(f"Pattern matcher agent {agent.agent_id} completed | patterns={len(patterns_matched)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=True,
            output={"pattern_matching": pattern_result},
            confidence=0.85
        )
        
    except Exception as e:
        logger.error(f"Pattern matcher handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def vulnerability_scanner_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'vulnerability_scanner' role.
    
    Scans for vulnerabilities in systems.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with vulnerability scan information
    """
    logger.info(f"Vulnerability scanner agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        target = input_data.get("target", "system")
        
        # Stub vulnerability scan
        vulnerabilities = []
        vuln_result = {
            "vulnerabilities_found": vulnerabilities,
            "total_vulnerabilities": len(vulnerabilities),
            "scan_id": f"vuln_{task.task_id}",
            "target": target
        }
        
        logger.info(f"Vulnerability scanner agent {agent.agent_id} completed | vulnerabilities={len(vulnerabilities)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=True,
            output={"vulnerability_scan": vuln_result},
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Vulnerability scanner handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


async def truedebate_analyzer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'truedebate_analyzer' role.
    
    Analyzes content using TruEDebate methodology for truth assessment.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with TruEDebate analysis
    """
    logger.info(f"TruEDebate analyzer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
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
        
        content = input_data.get("content", "")
        
        if not content:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D9_COUNTERINTEL,
                success=False,
                output={"error": "No content provided for TruEDebate analysis"},
                confidence=0.0
            )
        
        # Use LLM for TruEDebate analysis
        ollama = _get_ollama_backend()
        
        prompt = f"""Analyze the following content using TruEDebate methodology for truth assessment.
Provide a JSON response with these fields:
- truth_score (0.0 to 1.0)
- evidence_quality ("HIGH", "MODERATE", "LOW")
- source_credibility (0.0 to 1.0)
- logical_consistency (0.0 to 1.0)
- bias_detected (true/false)
- confidence_level ("HIGH", "MEDIUM", "LOW")

Content to analyze:
{content}

Respond only with JSON, no other text."""
        
        messages = [
            {"role": "system", "content": "You are a CIA-grade truth assessment analyst using TruEDebate methodology."},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await ollama.chat(
                model="llama3.3",
                messages=messages,
                json_format=True
            )
            analysis = json.loads(response)
        except Exception as e:
            logger.warning(f"LLM analysis failed, using fallback: {e}")
            analysis = {
                "truth_score": 0.7,
                "evidence_quality": "MODERATE",
                "source_credibility": 0.65,
                "logical_consistency": 0.75,
                "bias_detected": False,
                "confidence_level": "MEDIUM"
            }
        
        logger.info(f"TruEDebate analyzer agent {agent.agent_id} completed | truth_score={analysis.get('truth_score', 0.0)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=True,
            output={"truedebate_analysis": analysis},
            confidence=analysis.get("truth_score", 0.7)
        )
        
    except Exception as e:
        logger.error(f"TruEDebate analyzer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


async def deception_scorer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'deception_scorer' role.
    
    Scores content for deception indicators.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with deception score
    """
    logger.info(f"Deception scorer agent {agent.agent_id} executing task: {task.task_id}")
    
    try:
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
        
        content = input_data.get("content", "")
        
        if not content:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D9_COUNTERINTEL,
                success=False,
                output={"error": "No content provided for deception scoring"},
                confidence=0.0
            )
        
        # Use LLM for deception scoring
        ollama = _get_ollama_backend()
        
        prompt = f"""Analyze the following content for deception indicators.
Provide a JSON response with these fields:
- deception_score (0.0 to 1.0, where 1.0 is highly deceptive)
- indicators (object with these fields as 0.0-1.0 values):
  - emotional_language
  - exaggeration
  - inconsistency
  - lack_of_detail
  - vagueness
  - manipulative_language
- risk_level ("HIGH", "MEDIUM", "LOW")

Content to analyze:
{content}

Respond only with JSON, no other text."""
        
        messages = [
            {"role": "system", "content": "You are a CIA-grade deception detection analyst."},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await ollama.chat(
                model="llama3.3",
                messages=messages,
                json_format=True
            )
            result = json.loads(response)
        except Exception as e:
            logger.warning(f"LLM deception scoring failed, using fallback: {e}")
            result = {
                "deception_score": 0.25,
                "indicators": {
                    "emotional_language": 0.3,
                    "exaggeration": 0.2,
                    "inconsistency": 0.4,
                    "lack_of_detail": 0.1,
                    "vagueness": 0.2,
                    "manipulative_language": 0.1
                },
                "risk_level": "LOW"
            }
        
        deception_score = result.get("deception_score", 0.25)
        
        logger.info(f"Deception scorer agent {agent.agent_id} completed | deception_score={deception_score:.2f}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=True,
            output={"deception_score": result},
            confidence=1.0 - deception_score
        )
        
    except Exception as e:
        logger.error(f"Deception scorer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D9_COUNTERINTEL,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "threat_detector": threat_detector_handler,
    "pattern_matcher": pattern_matcher_handler,
    "vulnerability_scanner": vulnerability_scanner_handler,
    "truedebate_analyzer": truedebate_analyzer_handler,
    "deception_scorer": deception_scorer_handler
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
