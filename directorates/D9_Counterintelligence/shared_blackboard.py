"""
D9 Shared Blackboard
====================
Shared memory for D9 Agent Team coordination.

Provides:
- Shared results storage
- Progress tracking
- Agent coordination
- Thread-safe operations
"""

import threading
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
from dataclasses import dataclass, field

logger = logging.getLogger("aegis.directorates.D9_Counterintelligence")


@dataclass
class BlackboardEntry:
    """Entry in the shared blackboard."""
    key: str
    value: Any
    agent_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)


class SharedBlackboard:
    """
    Thread-safe shared memory for D9 Agent Team.
    
    Used for:
    - Sharing results between agents
    - Tracking mission progress
    - Coordinating agent activities
    """
    
    def __init__(self):
        self._data: Dict[str, BlackboardEntry] = {}
        self._lock = threading.RLock()
        self._subscribers: Dict[str, List[str]] = {}  # key -> list of agent_ids
        
    def write(self, key: str, value: Any, agent_id: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """
        Write to the blackboard.
        
        Args:
            key: The key to write to
            value: The value to store
            agent_id: ID of the agent writing
            metadata: Optional metadata
        """
        with self._lock:
            entry = BlackboardEntry(
                key=key,
                value=value,
                agent_id=agent_id,
                timestamp=datetime.now(timezone.utc),
                metadata=metadata or {}
            )
            self._data[key] = entry
            logger.debug(f"Blackboard write: {key} by {agent_id}")
    
    def read(self, key: str) -> Optional[Any]:
        """
        Read from the blackboard.
        
        Args:
            key: The key to read
            
        Returns:
            The value if exists, None otherwise
        """
        with self._lock:
            entry = self._data.get(key)
            return entry.value if entry else None
    
    def get_entry(self, key: str) -> Optional[BlackboardEntry]:
        """Get full entry including metadata."""
        with self._lock:
            return self._data.get(key)
    
    def has_key(self, key: str) -> bool:
        """Check if key exists."""
        with self._lock:
            return key in self._data
    
    def list_keys(self, prefix: Optional[str] = None) -> List[str]:
        """
        List all keys, optionally filtered by prefix.
        
        Args:
            prefix: Optional prefix to filter by
            
        Returns:
            List of matching keys
        """
        with self._lock:
            if prefix:
                return [k for k in self._data.keys() if k.startswith(prefix)]
            return list(self._data.keys())
    
    def delete(self, key: str) -> bool:
        """
        Delete a key from the blackboard.
        
        Args:
            key: The key to delete
            
        Returns:
            True if deleted, False if not found
        """
        with self._lock:
            if key in self._data:
                del self._data[key]
                logger.debug(f"Blackboard delete: {key}")
                return True
            return False
    
    def clear(self) -> None:
        """Clear all entries."""
        with self._lock:
            self._data.clear()
            logger.debug("Blackboard cleared")
    
    def subscribe(self, key: str, agent_id: str) -> None:
        """
        Subscribe an agent to a key (for future notification system).
        
        Args:
            key: The key to subscribe to
            agent_id: ID of the agent subscribing
        """
        with self._lock:
            if key not in self._subscribers:
                self._subscribers[key] = []
            if agent_id not in self._subscribers[key]:
                self._subscribers[key].append(agent_id)
    
    def get_subscribers(self, key: str) -> List[str]:
        """Get list of subscribers for a key."""
        with self._lock:
            return self._subscribers.get(key, []).copy()
    
    def get_all_data(self) -> Dict[str, Any]:
        """
        Get all data (for debugging/checkpointing).
        
        Returns:
            Copy of all key-value pairs
        """
        with self._lock:
            return {k: v.value for k, v in self._data.items()}
