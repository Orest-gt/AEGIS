"""
D9 Worker Agent Base Class
==========================
Base class for all D9 worker agents.

Worker agents are identical at the base level but receive dynamic roles
from the Director Agent. They use existing D9 counterintelligence logic and communicate
via A2A protocol.
"""

import asyncio
import logging
import inspect
import uuid
from typing import Any, Dict, Optional
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D9_Counterintelligence.shared_blackboard import SharedBlackboard

logger = logging.getLogger("aegis.directorates.D9_Counterintelligence")


class WorkerAgent(ABC):
    """
    Base class for D9 worker agents.
    
    All workers share this base implementation but receive dynamic roles
    from the Director Agent. They have independent state and use the
    Shared Blackboard for coordination.
    """
    
    def __init__(self, agent_id: Optional[str] = None, blackboard: Optional[SharedBlackboard] = None):
        """
        Initialize worker agent.
        
        Args:
            agent_id: Unique agent ID (generated if not provided)
            blackboard: Shared blackboard for coordination
        """
        self.agent_id = agent_id or f"worker_{uuid.uuid4().hex[:8]}"
        self.blackboard = blackboard or SharedBlackboard()
        self.role: Optional[str] = None
        self.state: Dict[str, Any] = {}
        self.created_at = datetime.now(timezone.utc)
        self.last_active: Optional[datetime] = None
        self.status = "IDLE"
        
        logger.info(f"Worker agent initialized: {self.agent_id}")
    
    def set_role(self, role: str) -> None:
        """
        Set the agent's role (assigned by Director Agent).
        
        Args:
            role: The role to assign (e.g., "threat_detector", "pattern_matcher")
        """
        self.role = role
        self.status = "READY"
        logger.info(f"Agent {self.agent_id} assigned role: {role}")
    
    def assign_task(self, task: TaskAssignment) -> TaskResult:
        """
        Assign a task to this worker agent.
        
        Args:
            task: The task assignment
            
        Returns:
            TaskResult with execution results
        """
        self.last_active = datetime.now(timezone.utc)
        self.status = "BUSY"
        
        logger.info(f"Agent {self.agent_id} (role: {self.role}) received task: {task.task_id}")
        
        try:
            # Write task assignment to blackboard
            self.blackboard.write(
                key=f"task_{task.task_id}_assignment",
                value=task.model_dump(mode="json"),
                agent_id=self.agent_id,
                metadata={"role": self.role}
            )
            
            # Execute the task based on role
            result = self._execute_task(task)
            
            # Write result to blackboard
            self.blackboard.write(
                key=f"task_{task.task_id}_result",
                value=result.model_dump(mode="json"),
                agent_id=self.agent_id,
                metadata={"role": self.role, "success": result.success}
            )
            
            self.status = "READY"
            return result
            
        except Exception as e:
            logger.error(f"Agent {self.agent_id} task execution failed: {e}")
            self.status = "ERROR"
            
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D9_COUNTERINTELLIGENCE,
                success=False,
                output={"error": str(e)},
                confidence=0.0
            )
    
    @abstractmethod
    def _execute_task(self, task: TaskAssignment) -> TaskResult:
        """
        Execute the task based on the agent's role.
        
        This method must be implemented by role-specific subclasses
        or dynamically assigned based on role.
        
        Args:
            task: The task to execute
            
        Returns:
            TaskResult with execution results
        """
        pass
    
    def get_state(self) -> Dict[str, Any]:
        """
        Get the agent's current state.
        
        Returns:
            Dictionary with agent state
        """
        return {
            "agent_id": self.agent_id,
            "role": self.role,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "last_active": self.last_active.isoformat() if self.last_active else None,
            "state": self.state
        }
    
    def update_state(self, key: str, value: Any) -> None:
        """
        Update a value in the agent's state.
        
        Args:
            key: State key
            value: State value
        """
        self.state[key] = value
        logger.debug(f"Agent {self.agent_id} state updated: {key}")
    
    def reset(self) -> None:
        """Reset the agent to IDLE state."""
        self.status = "IDLE"
        self.state.clear()
        self.last_active = None
        logger.info(f"Agent {self.agent_id} reset to IDLE")


class RoleBasedWorker(WorkerAgent):
    """
    Worker agent that dynamically executes tasks based on assigned role.
    
    Uses role-specific tool functions that are registered at runtime.
    """
    
    def __init__(self, agent_id: Optional[str] = None, blackboard: Optional[SharedBlackboard] = None):
        super().__init__(agent_id, blackboard)
        self._role_handlers: Dict[str, callable] = {}
    
    def register_role_handler(self, role: str, handler: callable) -> None:
        """
        Register a handler function for a specific role.
        
        Args:
            role: The role name
            handler: The function to call for this role
        """
        self._role_handlers[role] = handler
        logger.debug(f"Registered handler for role: {role}")
    
    def _execute_task(self, task: TaskAssignment) -> TaskResult:
        """
        Execute task using role-specific handler.
        
        Args:
            task: The task to execute
            
        Returns:
            TaskResult with execution results
        """
        if not self.role:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D9_COUNTERINTELLIGENCE,
                success=False,
                output={"error": "Agent has no role assigned"},
                confidence=0.0
            )
        
        if self.role not in self._role_handlers:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D9_COUNTERINTELLIGENCE,
                success=False,
                output={"error": f"No handler registered for role: {self.role}"},
                confidence=0.0
            )
        
        handler = self._role_handlers[self.role]
        
        # Handle async handlers by bridging to sync context
        if inspect.iscoroutinefunction(handler):
            return asyncio.run(handler(task, self))
        else:
            return handler(task, self)
