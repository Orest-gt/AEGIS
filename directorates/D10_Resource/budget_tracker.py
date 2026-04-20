"""
D10 — Resource Management
============================
Enforce hard resource caps (CPU, memory, disk) set at onboarding.
Auto-halt on threshold breach → ASYNC_EXCEPTION to Director.
Real-time resource tracking with JSON file persistence.

Blueprint Rules:
  - User sets hard caps at onboarding.
  - D10 fires WARNING at 80% consumption.
  - D10 fires HALT at 100% consumption.
  - No exceptions to resource enforcement.
"""

from __future__ import annotations

import json
import logging
import psutil
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from core.exceptions_channel import AsyncExceptionChannel
    from core.kill_switch import KillSwitch

logger = logging.getLogger("aegis.directorates.D10_Resource")

_RESOURCE_STATE_FILE = Path("state/d10_resources.json")


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


class ResourceTransaction(BaseModel):
    """A single resource event recorded by D10."""
    transaction_id: str = Field(default_factory=lambda: str(uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    cpu_percent: float = Field(default=0.0, ge=0.0, le=100.0, description="CPU usage percentage")
    memory_mb: float = Field(default=0.0, ge=0.0, description="Memory usage in MB")
    disk_mb: float = Field(default=0.0, ge=0.0, description="Disk usage in MB")
    source_directorate: str
    description: str
    mission_id: str | None = None


class ResourceCaps(BaseModel):
    """Resource caps set by the Director."""
    cpu_percent: float = Field(default=80.0, ge=0.0, le=100.0, description="CPU cap in percent")
    memory_mb: float = Field(default=8192.0, ge=0.0, description="Memory cap in MB")
    disk_mb: float = Field(default=102400.0, ge=0.0, description="Disk cap in MB")


class DirectorateResourceCaps(BaseModel):
    """Per-directorate resource caps."""
    cpu_percent: float = Field(default=20.0, ge=0.0, le=100.0, description="CPU cap in percent")
    memory_mb: float = Field(default=1024.0, ge=0.0, description="Memory cap in MB")
    disk_mb: float = Field(default=10240.0, ge=0.0, description="Disk cap in MB")


class DirectorateUsage(BaseModel):
    """Per-directorate resource usage tracking."""
    current_cpu: float = Field(default=0.0, ge=0.0, le=100.0)
    current_memory_mb: float = Field(default=0.0, ge=0.0)
    current_disk_mb: float = Field(default=0.0, ge=0.0)
    task_count: int = 0
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ResourceState(BaseModel):
    """Persisted resource state — JSON file in state/."""
    caps: ResourceCaps = Field(default_factory=ResourceCaps)
    warning_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    current_cpu: float = Field(default=0.0, ge=0.0, le=100.0)
    current_memory_mb: float = Field(default=0.0, ge=0.0)
    current_disk_mb: float = Field(default=0.0, ge=0.0)
    transaction_count: int = 0
    transactions: list[ResourceTransaction] = Field(default_factory=list)
    warning_fired: bool = False  # Track if 80% warning was already sent
    halted: bool = False  # Track if 100% halt was triggered
    # Per-directorate tracking
    directorate_caps: dict[str, DirectorateResourceCaps] = Field(default_factory=dict)
    directorate_usage: dict[str, DirectorateUsage] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Resource Tracker
# ---------------------------------------------------------------------------


class ResourceTracker:
    """
    D10's core engine — real-time resource tracking with automatic
    threshold enforcement.

    Invariants:
      - WARNING at 80% of cap. Fires once, then continues.
      - HALT at 100% of cap. Full stop. No further resource usage allowed.
      - Resource caps are immutable once set (Director must create a new tracker to change it).
    """

    def __init__(
        self,
        cpu_cap: float = 80.0,
        memory_cap_mb: float = 8192.0,
        disk_cap_mb: float = 102400.0,
        exception_channel: AsyncExceptionChannel | None = None,
        kill_switch: KillSwitch | None = None,
        warning_threshold: float = 0.8,
    ):
        self._exception_channel = exception_channel
        self._kill_switch = kill_switch
        self._state = self._load_or_create(cpu_cap, memory_cap_mb, disk_cap_mb, warning_threshold)

        logger.info(
            "D10 ResourceTracker initialized | CPU=%.1f%% | Memory=%.1fMB | Disk=%.1fMB",
            self._state.caps.cpu_percent,
            self._state.caps.memory_mb,
            self._state.caps.disk_mb,
        )

    # -------------------------------------------------------------------
    # State Persistence
    # -------------------------------------------------------------------

    def _load_or_create(self, cpu_cap: float, memory_cap_mb: float, disk_cap_mb: float, warning_threshold: float) -> ResourceState:
        """Load existing resource state or create a fresh one."""
        if _RESOURCE_STATE_FILE.exists():
            try:
                data = json.loads(_RESOURCE_STATE_FILE.read_text(encoding="utf-8"))
                state = ResourceState.model_validate(data)
                logger.info("D10 loaded existing resource state.")
                return state
            except Exception as e:
                logger.error("Failed to load D10 resource state: %s — creating new.", e)

        caps = ResourceCaps(cpu_percent=cpu_cap, memory_mb=memory_cap_mb, disk_mb=disk_cap_mb)
        return ResourceState(caps=caps, warning_threshold=warning_threshold)

    def _persist(self) -> None:
        """Persist resource state to disk."""
        _RESOURCE_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _RESOURCE_STATE_FILE.write_text(
            self._state.model_dump_json(indent=2),
            encoding="utf-8",
        )

    # -------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------

    @property
    def caps(self) -> ResourceCaps:
        """The Director-set resource caps."""
        return self._state.caps

    @property
    def current_cpu(self) -> float:
        """Current CPU usage percentage."""
        return self._state.current_cpu

    @property
    def current_memory_mb(self) -> float:
        """Current memory usage in MB."""
        return self._state.current_memory_mb

    @property
    def current_disk_mb(self) -> float:
        """Current disk usage in MB."""
        return self._state.current_disk_mb

    @property
    def cpu_usage_pct(self) -> float:
        """CPU usage as a fraction of cap (0.0 to 1.0+)."""
        if self._state.caps.cpu_percent <= 0:
            return 1.0
        return self._state.current_cpu / self._state.caps.cpu_percent

    @property
    def memory_usage_pct(self) -> float:
        """Memory usage as a fraction of cap (0.0 to 1.0+)."""
        if self._state.caps.memory_mb <= 0:
            return 1.0
        return self._state.current_memory_mb / self._state.caps.memory_mb

    @property
    def disk_usage_pct(self) -> float:
        """Disk usage as a fraction of cap (0.0 to 1.0+)."""
        if self._state.caps.disk_mb <= 0:
            return 1.0
        return self._state.current_disk_mb / self._state.caps.disk_mb

    @property
    def max_usage_pct(self) -> float:
        """Maximum resource usage fraction across all resources."""
        return max(self.cpu_usage_pct, self.memory_usage_pct, self.disk_usage_pct)

    @property
    def is_halted(self) -> bool:
        """Whether resource usage has been halted due to cap exhaustion."""
        return self._state.halted

    def record_resource_usage(
        self,
        source_directorate: str,
        description: str,
        mission_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Record current resource usage and enforce resource caps.

        Returns a dict with:
          - 'accepted': bool — whether the usage was recorded
          - 'warning': bool — whether this triggered a resource warning
          - 'halted': bool — whether this triggered a resource halt
          - 'max_usage_pct': float — current maximum usage percentage
        """
        # Get current system resource usage
        try:
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory_mb = psutil.virtual_memory().used / (1024 * 1024)
            disk_mb = psutil.disk_usage('/').used / (1024 * 1024) if hasattr(psutil, 'disk_usage') else 0
        except Exception as e:
            logger.warning(f"Failed to get system resource usage: {e}")
            cpu_percent = 0.0
            memory_mb = 0.0
            disk_mb = 0.0

        # Update current usage
        self._state.current_cpu = cpu_percent
        self._state.current_memory_mb = memory_mb
        self._state.current_disk_mb = disk_mb

        # If already halted, reject all new usage
        if self._state.halted:
            logger.warning(
                "D10 REJECTED resource usage from %s — resource HALTED.",
                source_directorate,
            )
            return {
                "accepted": False,
                "warning": False,
                "halted": True,
                "max_usage_pct": self.max_usage_pct,
                "reason": "Resource caps exhausted. System halted.",
            }

        # Record the transaction
        tx = ResourceTransaction(
            cpu_percent=cpu_percent,
            memory_mb=memory_mb,
            disk_mb=disk_mb,
            source_directorate=source_directorate,
            description=description,
            mission_id=mission_id,
        )
        self._state.transactions.append(tx)
        self._state.transaction_count += 1
        
        # Track per-directorate usage
        if source_directorate not in self._state.directorate_usage:
            self._state.directorate_usage[source_directorate] = DirectorateUsage()
        
        dir_usage = self._state.directorate_usage[source_directorate]
        dir_usage.current_cpu = cpu_percent
        dir_usage.current_memory_mb = memory_mb
        dir_usage.current_disk_mb = disk_mb
        dir_usage.task_count += 1
        dir_usage.last_updated = datetime.now(timezone.utc)

        result: dict[str, Any] = {
            "accepted": True,
            "warning": False,
            "halted": False,
            "max_usage_pct": self.max_usage_pct,
        }

        # Check HALT threshold (100%)
        if self.max_usage_pct >= 1.0:
            self._state.halted = True
            result["halted"] = True
            logger.critical(
                "🛑 D10 RESOURCE HALT | CPU=%.1f%%/%.1f%% | Memory=%.1fMB/%.1fMB | Disk=%.1fMB/%.1fMB (%.1f%%)",
                self.current_cpu, self.caps.cpu_percent,
                self.current_memory_mb, self.caps.memory_mb,
                self.current_disk_mb, self.caps.disk_mb,
                self.max_usage_pct * 100,
            )
            self._persist()
            self._fire_halt()
            return result

        # Check WARNING threshold (80%)
        if not self._state.warning_fired and self.max_usage_pct >= self._state.warning_threshold:
            self._state.warning_fired = True
            result["warning"] = True
            logger.warning(
                "⚠️ D10 RESOURCE WARNING | CPU=%.1f%%/%.1f%% | Memory=%.1fMB/%.1fMB | Disk=%.1fMB/%.1fMB (%.1f%%)",
                self.current_cpu, self.caps.cpu_percent,
                self.current_memory_mb, self.caps.memory_mb,
                self.current_disk_mb, self.caps.disk_mb,
                self.max_usage_pct * 100,
            )
            self._fire_warning()

        self._persist()

        logger.info(
            "D10 recorded resource usage from %s | CPU=%.1f%% | Memory=%.1fMB | Disk=%.1fMB | max=%.1f%%",
            source_directorate,
            cpu_percent, memory_mb, disk_mb,
            self.max_usage_pct * 100,
        )
        return result

    def get_summary(self) -> dict[str, Any]:
        """Return a summary of the current resource state for reporting."""
        return {
            "caps": {
                "cpu_percent": self.caps.cpu_percent,
                "memory_mb": self.caps.memory_mb,
                "disk_mb": self.caps.disk_mb,
            },
            "current": {
                "cpu_percent": round(self.current_cpu, 2),
                "memory_mb": round(self.current_memory_mb, 2),
                "disk_mb": round(self.current_disk_mb, 2),
            },
            "usage": {
                "cpu_pct": round(self.cpu_usage_pct * 100, 2),
                "memory_pct": round(self.memory_usage_pct * 100, 2),
                "disk_pct": round(self.disk_usage_pct * 100, 2),
                "max_pct": round(self.max_usage_pct * 100, 2),
            },
            "transaction_count": self._state.transaction_count,
            "warning_fired": self._state.warning_fired,
            "halted": self._state.halted,
        }

    def get_transactions(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return the most recent resource transactions."""
        txs = self._state.transactions[-limit:]
        return [json.loads(tx.model_dump_json()) for tx in reversed(txs)]
    
    def set_directorate_caps(
        self,
        directorate: str,
        cpu_percent: float,
        memory_mb: float,
        disk_mb: float,
    ) -> None:
        """Set resource caps for a specific directorate."""
        caps = DirectorateResourceCaps(
            cpu_percent=cpu_percent,
            memory_mb=memory_mb,
            disk_mb=disk_mb,
        )
        self._state.directorate_caps[directorate] = caps
        self._persist()
        logger.info(
            "D10 set caps for %s | CPU=%.1f%% | Memory=%.1fMB | Disk=%.1fMB",
            directorate, cpu_percent, memory_mb, disk_mb,
        )
    
    def get_directorate_caps(self, directorate: str) -> DirectorateResourceCaps | None:
        """Get resource caps for a specific directorate."""
        return self._state.directorate_caps.get(directorate)
    
    def get_directorate_usage(self, directorate: str) -> DirectorateUsage | None:
        """Get current resource usage for a specific directorate."""
        return self._state.directorate_usage.get(directorate)
    
    def check_directorate_caps(
        self,
        directorate: str,
        cpu_percent: float,
        memory_mb: float,
        disk_mb: float,
    ) -> dict[str, Any]:
        """
        Check if resource usage is within directorate caps.
        
        Returns dict with:
          - within_caps: bool
          - cpu_pct: float (usage/cap)
          - memory_pct: float (usage/cap)
          - disk_pct: float (usage/cap)
          - max_pct: float
        """
        caps = self._state.directorate_caps.get(directorate)
        
        if not caps:
            # No directorate-specific caps, use global caps
            return {
                "within_caps": True,
                "cpu_pct": cpu_percent / self.caps.cpu_percent if self.caps.cpu_percent > 0 else 1.0,
                "memory_pct": memory_mb / self.caps.memory_mb if self.caps.memory_mb > 0 else 1.0,
                "disk_pct": disk_mb / self.caps.disk_mb if self.caps.disk_mb > 0 else 1.0,
                "max_pct": max(
                    cpu_percent / self.caps.cpu_percent if self.caps.cpu_percent > 0 else 1.0,
                    memory_mb / self.caps.memory_mb if self.caps.memory_mb > 0 else 1.0,
                    disk_mb / self.caps.disk_mb if self.caps.disk_mb > 0 else 1.0,
                ),
                "using_global_caps": True,
            }
        
        cpu_pct = cpu_percent / caps.cpu_percent if caps.cpu_percent > 0 else 1.0
        memory_pct = memory_mb / caps.memory_mb if caps.memory_mb > 0 else 1.0
        disk_pct = disk_mb / caps.disk_mb if caps.disk_mb > 0 else 1.0
        max_pct = max(cpu_pct, memory_pct, disk_pct)
        
        return {
            "within_caps": max_pct < 1.0,
            "cpu_pct": cpu_pct,
            "memory_pct": memory_pct,
            "disk_pct": disk_pct,
            "max_pct": max_pct,
            "using_global_caps": False,
        }
    
    def predict_scaling_needs(self, directorate: str) -> dict[str, Any]:
        """
        Simple predictive scaling based on historical usage patterns.
        
        Returns dict with:
          - scale_up_needed: bool
          - scale_down_needed: bool
          - recommended_cpu_cap: float
          - recommended_memory_cap: float
          - reasoning: str
        """
        usage = self._state.directorate_usage.get(directorate)
        
        if not usage or usage.task_count < 5:
            return {
                "scale_up_needed": False,
                "scale_down_needed": False,
                "recommended_cpu_cap": 0.0,
                "recommended_memory_cap": 0.0,
                "reasoning": "Insufficient data for prediction",
            }
        
        caps = self._state.directorate_caps.get(directorate)
        
        if not caps:
            return {
                "scale_up_needed": False,
                "scale_down_needed": False,
                "recommended_cpu_cap": 0.0,
                "recommended_memory_cap": 0.0,
                "reasoning": "No directorate caps set",
            }
        
        # Simple heuristic: if consistently above 80% of cap, recommend scale up
        cpu_usage_pct = usage.current_cpu / caps.cpu_percent if caps.cpu_percent > 0 else 0
        memory_usage_pct = usage.current_memory_mb / caps.memory_mb if caps.memory_mb > 0 else 0
        
        scale_up_needed = max(cpu_usage_pct, memory_usage_pct) > 0.8
        scale_down_needed = max(cpu_usage_pct, memory_usage_pct) < 0.3
        
        recommended_cpu_cap = caps.cpu_percent * 1.5 if scale_up_needed else caps.cpu_percent * 0.8 if scale_down_needed else caps.cpu_percent
        recommended_memory_cap = caps.memory_mb * 1.5 if scale_up_needed else caps.memory_mb * 0.8 if scale_down_needed else caps.memory_mb
        
        reasoning = []
        if scale_up_needed:
            reasoning.append(f"High resource usage (CPU: {cpu_usage_pct:.1%}, Memory: {memory_usage_pct:.1%})")
        if scale_down_needed:
            reasoning.append(f"Low resource usage (CPU: {cpu_usage_pct:.1%}, Memory: {memory_usage_pct:.1%})")
        if not scale_up_needed and not scale_down_needed:
            reasoning.append("Resource usage within acceptable range")
        
        return {
            "scale_up_needed": scale_up_needed,
            "scale_down_needed": scale_down_needed,
            "recommended_cpu_cap": recommended_cpu_cap,
            "recommended_memory_cap": recommended_memory_cap,
            "reasoning": "; ".join(reasoning),
        }

    # -------------------------------------------------------------------
    # Exception Integration
    # -------------------------------------------------------------------

    def _fire_warning(self) -> None:
        """Fire ASYNC_EXCEPTION resource warning at 80%."""
        if self._exception_channel:
            self._exception_channel.fire_budget_warning(
                current_pct=self.max_usage_pct * 100,
                cap=self.max_usage_pct * 100,
            )

    def _fire_halt(self) -> None:
        """Fire ASYNC_EXCEPTION resource halt at 100% and trigger Kill Switch."""
        if self._exception_channel:
            self._exception_channel.fire_budget_halt(cap=self.max_usage_pct * 100)
        if self._kill_switch:
            self._kill_switch.halt_system(
                reason=f"Resource caps exhausted (max usage: {self.max_usage_pct * 100:.1f}%)",
                source="D10_Resource",
            )
