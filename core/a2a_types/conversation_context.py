"""
Conversation Context Manager
=============================
Flow-state and context retention for A2A messaging.

Following principles: Simple > Stable > Remember everything
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pathlib import Path
from uuid import uuid4

logger = logging.getLogger("aegis.core.a2a_types.conversation_context")


class Message:
    """A single message in the conversation context."""
    
    def __init__(
        self,
        sender: str,
        content: str,
        message_type: str = "task_assignment",
        timestamp: Optional[datetime] = None,
        message_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.message_id = message_id or str(uuid4())
        self.sender = sender
        self.content = content
        self.message_type = message_type
        self.timestamp = timestamp or datetime.now(timezone.utc)
        self.metadata = metadata or {}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "sender": self.sender,
            "content": self.content,
            "message_type": self.message_type,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        return cls(
            sender=data["sender"],
            content=data["content"],
            message_type=data.get("message_type", "task_assignment"),
            timestamp=datetime.fromisoformat(data["timestamp"]) if data.get("timestamp") else None,
            message_id=data.get("message_id"),
            metadata=data.get("metadata", {}),
        )


class ConversationContext:
    """Manages conversation context between directorates."""
    
    def __init__(
        self,
        conversation_id: Optional[str] = None,
        participants: Optional[List[str]] = None,
        max_history: int = 50,
    ):
        self.conversation_id = conversation_id or str(uuid4())
        self.participants = participants or []
        self.messages: List[Message] = []
        self.max_history = max_history
        self.created_at = datetime.now(timezone.utc)
        self.last_updated = datetime.now(timezone.utc)
        self.state: Dict[str, Any] = {}
        
        logger.info(f"Conversation context created: {self.conversation_id}")
    
    def add_message(
        self,
        sender: str,
        content: str,
        message_type: str = "task_assignment",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Message:
        """Add a message to the conversation context."""
        message = Message(
            sender=sender,
            content=content,
            message_type=message_type,
            metadata=metadata,
        )
        
        self.messages.append(message)
        
        # Trim history if needed
        if len(self.messages) > self.max_history:
            self.messages = self.messages[-self.max_history:]
        
        # Update participants
        if sender not in self.participants:
            self.participants.append(sender)
        
        self.last_updated = datetime.now(timezone.utc)
        
        logger.debug(
            f"Message added to conversation {self.conversation_id}: {sender} -> {message_type}"
        )
        
        return message
    
    def get_recent_messages(
        self,
        limit: int = 10,
        sender: Optional[str] = None,
        message_type: Optional[str] = None,
    ) -> List[Message]:
        """Get recent messages with optional filters."""
        messages = self.messages[-limit:]
        
        if sender:
            messages = [m for m in messages if m.sender == sender]
        
        if message_type:
            messages = [m for m in messages if m.message_type == message_type]
        
        return messages
    
    def get_conversation_summary(self) -> str:
        """Generate a summary of the conversation context."""
        if not self.messages:
            return "No messages in conversation"
        
        summary_parts = [
            f"Conversation ID: {self.conversation_id}",
            f"Participants: {', '.join(self.participants)}",
            f"Message count: {len(self.messages)}",
            f"Last updated: {self.last_updated.isoformat()}",
        ]
        
        return " | ".join(summary_parts)
    
    def get_context_for_agent(self, agent_id: str) -> Dict[str, Any]:
        """Get context relevant for a specific agent."""
        relevant_messages = [
            m for m in self.messages
            if m.sender == agent_id or any(p in m.content for p in self.participants)
        ]
        
        return {
            "conversation_id": self.conversation_id,
            "agent_id": agent_id,
            "participants": self.participants,
            "message_count": len(relevant_messages),
            "recent_messages": [m.to_dict() for m in relevant_messages[-5:]],
            "state": self.state,
        }
    
    def update_state(self, key: str, value: Any) -> None:
        """Update the conversation state."""
        self.state[key] = value
        self.last_updated = datetime.now(timezone.utc)
    
    def get_state(self, key: Optional[str] = None) -> Any:
        """Get conversation state or a specific key."""
        if key:
            return self.state.get(key)
        return self.state
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize conversation context to dictionary."""
        return {
            "conversation_id": self.conversation_id,
            "participants": self.participants,
            "messages": [m.to_dict() for m in self.messages],
            "max_history": self.max_history,
            "created_at": self.created_at.isoformat(),
            "last_updated": self.last_updated.isoformat(),
            "state": self.state,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationContext":
        """Deserialize conversation context from dictionary."""
        context = cls(
            conversation_id=data.get("conversation_id"),
            participants=data.get("participants"),
            max_history=data.get("max_history", 50),
        )
        
        context.messages = [Message.from_dict(m) for m in data.get("messages", [])]
        context.created_at = datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(timezone.utc)
        context.last_updated = datetime.fromisoformat(data["last_updated"]) if data.get("last_updated") else datetime.now(timezone.utc)
        context.state = data.get("state", {})
        
        return context


class ContextManager:
    """Manages multiple conversation contexts."""
    
    def __init__(self, storage_dir: str = "state/conversation_contexts"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.contexts: Dict[str, ConversationContext] = {}
        self._load_contexts()
    
    def _load_contexts(self) -> None:
        """Load conversation contexts from storage."""
        for context_file in self.storage_dir.glob("*.json"):
            try:
                data = json.loads(context_file.read_text(encoding="utf-8"))
                context = ConversationContext.from_dict(data)
                self.contexts[context.conversation_id] = context
                logger.info(f"Loaded context: {context.conversation_id}")
            except Exception as e:
                logger.error(f"Failed to load context from {context_file}: {e}")
    
    def _save_context(self, context: ConversationContext) -> None:
        """Save conversation context to storage."""
        context_file = self.storage_dir / f"{context.conversation_id}.json"
        context_file.write_text(
            json.dumps(context.to_dict(), indent=2),
            encoding="utf-8",
        )
    
    def get_or_create_context(
        self,
        conversation_id: Optional[str] = None,
        participants: Optional[List[str]] = None,
    ) -> ConversationContext:
        """Get existing context or create a new one."""
        if conversation_id and conversation_id in self.contexts:
            return self.contexts[conversation_id]
        
        context = ConversationContext(
            conversation_id=conversation_id,
            participants=participants,
        )
        self.contexts[context.conversation_id] = context
        self._save_context(context)
        
        return context
    
    def get_context(self, conversation_id: str) -> Optional[ConversationContext]:
        """Get a conversation context by ID."""
        return self.contexts.get(conversation_id)
    
    def delete_context(self, conversation_id: str) -> None:
        """Delete a conversation context."""
        if conversation_id in self.contexts:
            del self.contexts[conversation_id]
            
            context_file = self.storage_dir / f"{conversation_id}.json"
            if context_file.exists():
                context_file.unlink()
            
            logger.info(f"Deleted context: {conversation_id}")
    
    def get_all_contexts(self) -> List[ConversationContext]:
        """Get all conversation contexts."""
        return list(self.contexts.values())


# Global context manager
_context_manager = None


def get_context_manager() -> ContextManager:
    """Get the global context manager instance."""
    global _context_manager
    if _context_manager is None:
        _context_manager = ContextManager()
    return _context_manager
