"""
D11 — Strategic Command Onboarding Process
============================================
Handles the interactive sequence where the User submits an objective,
D11 requests clarifications, and automatically generates a JSON 
Scope Manifest via Ollama.
"""

import json
import logging
import uuid
from typing import Dict, Any, List

from core.llm_gateway import LLMGateway
from directorates.D11_Command.executive import Executive

logger = logging.getLogger("aegis.directorates.D11_Command.onboarding")

class OnboardingSession:
    def __init__(self, objective: str):
        self.session_id: str = f"obs_{uuid.uuid4().hex[:8]}"
        self.objective: str = objective
        self.history: List[Dict[str, str]] = [
            {
                "role": "system",
                "content": (
                    "You are D11 Strategic Command of AEGIS, an autonomous local intelligence agency. "
                    "Your job is to analyze the user's objective and ask 1-3 clarifying questions to "
                    "determine operational boundaries, resource caps, and ethics before execution. "
                    "Be highly professional, direct, and concise."
                )
            },
            {
                "role": "user",
                "content": f"My objective is: {objective}"
            }
        ]
        self.manifest: Dict[str, Any] | None = None
        self.mission_id: str | None = None

class OnboardingManager:
    def __init__(self, exception_channel=None, executive: Executive = None):
        self._sessions: Dict[str, OnboardingSession] = {}
        self.gateway = LLMGateway(exception_channel=exception_channel)
        self.executive = executive

    async def start_session(self, objective: str) -> Dict[str, Any]:
        """Start a new session and get the initial clarifying questions from Ollama."""
        session = OnboardingSession(objective)
        self._sessions[session.session_id] = session
        
        reply = await self.gateway.chat(session.history, tier="medium")
        session.history.append({"role": "assistant", "content": reply})
        
        return {
            "session_id": session.session_id,
            "status": "AWAITING_CLARIFICATION",
            "message": reply
        }

    async def clarify(self, session_id: str, answers: str) -> Dict[str, Any]:
        """Submit user answers and trigger the JSON manifest generation."""
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError("Unknown session ID")
            
        session.history.append({"role": "user", "content": answers})
        
        # Now we ask Ollama to generate the final scope manifest.
        # We append a strong system prompt instruction for JSON output.
        manifest_instruction = {
            "role": "system",
            "content": (
                "Based on the objective and Director's answers, generate a formal Scope Manifest. "
                "You MUST output valid JSON conforming EXACTLY to this schema:\n"
                "{\n"
                '  "scope_assessment": "Brief summary of objective and boundaries",\n'
                '  "legal_rating": "GREEN",\n'
                '  "tasks": [\n'
                '    {"task_id": "t1", "title": "...", "target_directorate": "D1", "description": "...", "priority": "NORMAL", "depends_on": []},\n'
                '    {"task_id": "t2", "title": "...", "target_directorate": "D2", "description": "...", "priority": "NORMAL", "depends_on": ["t1"]},\n'
                '    {"task_id": "t3", "title": "...", "target_directorate": "D3", "description": "...", "priority": "NORMAL", "depends_on": ["t2"]},\n'
                '    {"task_id": "t4", "title": "...", "target_directorate": "D4", "description": "...", "priority": "NORMAL", "depends_on": ["t3"]}\n'
                '  ]\n'
                "}\n\n"
                "MANDATORY INTELLIGENCE PIPELINE (follow in order):\n"
                "  Stage 1 — D1 (COLLECTION): Search the surface web using DuckDuckGo. depends_on: []\n"
                "  Stage 2 — D2 (VALIDATION): Score source reliability and domain trust. depends_on: [t1]\n"
                "  Stage 3 — D3 (ANALYSIS): Extract entities and synthesize findings. depends_on: [t2]\n"
                "  Stage 4 — D4 (KNOWLEDGE): Store the analysis and relationships. depends_on: [t3]\n\n"
                "RULES:\n"
                "  - Every mission MUST use this 4-stage pipeline.\n"
                "  - Use the exact task_id strings (t1, t2, t3, t4) in depends_on arrays.\n"
                "  - D7 (COMMUNICATION) is triggered automatically; do NOT include it in tasks.\n"
                "  - Do NOT assign search tasks to D11 or D7.\n"
                "  - legal_rating MUST be GREEN, YELLOW, or RED.\n"
            )
        }
        
        # Clone history and inject the JSON demand
        manifest_chat = list(session.history)
        manifest_chat.append(manifest_instruction)
        manifest_chat.append({
            "role": "user", 
            "content": "Please generate the JSON Scope Manifest now."
        })
        
        raw_manifest = await self.gateway.chat(manifest_chat, json_format=True, tier="medium")
        session.history.append({"role": "assistant", "content": raw_manifest})
        
        try:
            parsed = json.loads(raw_manifest)
            
            # --- GUARD RAIL: Force Search Tasks to D1 ---
            search_keywords = ["search", "find", "collect", "scout", "scrape", "acquire"]
            
            # PIPELINE MAPPING: Force t1->D1, t2->D2, t3->D3, t4->D4
            pipeline_map = {"t1": "D1", "t2": "D2", "t3": "D3", "t4": "D4"}
            
            for task in parsed.get("tasks", []):
                t_id = task.get("task_id", "").lower()
                desc = task.get("description", "").lower()
                target = task.get("target_directorate", "")
                
                # Force pipeline targets if they follow the prompt's ID suggestion
                if t_id in pipeline_map:
                    if target != pipeline_map[t_id]:
                        logger.warning("Correcting pipeline target %s -> %s for task: %s", target, pipeline_map[t_id], t_id)
                        task["target_directorate"] = pipeline_map[t_id]
                
                # General search keyword guard
                elif any(k in desc for k in search_keywords) and target not in ["D1", "D2", "D3"]:
                    logger.warning("Correcting hallucinated target %s -> D1 for task: %s", target, task.get("title"))
                    task["target_directorate"] = "D1"

            session.manifest = parsed
            return {
                "session_id": session.session_id,
                "status": "MANIFEST_READY",
                "manifest": parsed
            }

        except json.JSONDecodeError:
            # Fallback if Ollama disobeys JSON strictness
            logger.error("Ollama failed to produce valid JSON manifest.")
            return {
                "session_id": session.session_id,
                "status": "ERROR",
                "error": "Failed to parse Scope Manifest JSON from intelligence engine.",
                "raw_output": raw_manifest
            }

    def authorize(self, session_id: str, signature: str) -> Dict[str, Any]:
        """Validate signature against AEGIS_SETTINGS and lock the manifest into D11 Executive."""
        session = self._sessions.get(session_id)
        if not session:
            raise ValueError("Unknown session ID")
            
        if not session.manifest:
            raise ValueError("Cannot authorize before manifest is ready")
            
        from core.settings import settings
        if signature != settings.DIRECTOR_TOKEN:
             raise ValueError("Invalid Digital Signature. Authorization denied.")
             
        # Compile mission into D11
        if not self.executive:
            raise RuntimeError("Executive Engine not bound to OnboardingManager")
            
        mission = self.executive.create_mission(
            title="Generated Mission",
            objective=session.objective,
            tasks=session.manifest.get("tasks", []),
            context={"scope": session.manifest.get("scope_assessment")}
        )
        
        session.mission_id = str(mission.mission_id)
        
        return {
            "session_id": session.session_id,
            "status": "DARK_MODE_ACTIVE",
            "mission_id": session.mission_id,
            "message": "AEGIS ENTERING DARK MODE. TERMINAL DETACHED."
        }
