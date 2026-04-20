"""
AEGIS Core — Kill Switch
========================
Circuit Breaker / Kill Switch for emergency system halt.
"""

from __future__ import annotations

import json
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class SystemStatus(str, Enum):
    """System operational status."""
    OPERATIONAL = "OPERATIONAL"
    HALTED = "HALTED"
    PARTIAL_HALT = "PARTIAL_HALT"


class KillSwitchState(BaseModel):
    """Persistent state of the Kill Switch."""
    status: SystemStatus = Field(default=SystemStatus.OPERATIONAL)
    active_halted_branches: set[str] = Field(default_factory=set)
    halt_records: list[dict] = Field(default_factory=list)


class KillSwitch:
    """
    Circuit Breaker / Kill Switch for emergency system halt.
    
    Provides:
    - Full system halt
    - Branch-level halt
    - Director-authorized resume
    - Persistent state
    """
    
    def __init__(self, exception_channel=None, state_file: Optional[Path] = None):
        self._exception_channel = exception_channel
        self._state_file = state_file or Path("state/kill_switch.json")
        self._state = self._load_state()
    
    def _load_state(self) -> KillSwitchState:
        """Load state from file."""
        if self._state_file.exists():
            try:
                data = json.loads(self._state_file.read_text(encoding="utf-8"))
                return KillSwitchState(**data)
            except Exception:
                pass
        return KillSwitchState()
    
    def _persist_state(self) -> None:
        """Persist state to file."""
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        data = self._state.model_dump()
        # Convert set to list for JSON serialization
        data["active_halted_branches"] = list(data.get("active_halted_branches", []))
        self._state_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    
    @property
    def status(self) -> SystemStatus:
        """Current system status."""
        return self._state.status
    
    @property
    def is_operational(self) -> bool:
        """Whether the system is operational."""
        return self._state.status == SystemStatus.OPERATIONAL
    
    def halt_system(self, reason: str, source: str = "System") -> None:
        """Trigger a full system halt."""
        self._state.status = SystemStatus.HALTED
        self._state.halt_records.append({
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "reason": reason,
            "source": source,
            "type": "FULL_HALT"
        })
        self._persist_state()
    
    def halt_branch(self, branch_id: str, reason: str, source: str = "System") -> None:
        """Halt a specific execution branch."""
        self._state.active_halted_branches.add(branch_id)
        self._state.status = SystemStatus.PARTIAL_HALT
        self._state.halt_records.append({
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "reason": reason,
            "source": source,
            "type": "BRANCH_HALT",
            "branch_id": branch_id
        })
        self._persist_state()
    
    def is_branch_halted(self, branch_id: str) -> bool:
        """Check if a specific branch is halted."""
        return branch_id in self._state.active_halted_branches
    
    def authorize_resume(self, director_token: str) -> bool:
        """
        Resume the system (Director authorization required).
        Returns True if authorized, False otherwise.
        """
        from core.settings import settings
        
        if director_token == settings.DIRECTOR_TOKEN:
            self._state.status = SystemStatus.OPERATIONAL
            self._state.active_halted_branches.clear()
            self._persist_state()
            return True
        return False