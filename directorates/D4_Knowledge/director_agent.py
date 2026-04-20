"""
D4 Director Agent
=================
The Director Agent for D4 Knowledge team.

Responsibilities:
- Receives TaskAssignment from D5 via A2A
- Analyzes mission requirements
- Decides how many worker agents to spawn
- Assigns dynamic roles to workers
- Coordinates task distribution
- Aggregates results
- Returns TaskResult to D5
"""

import logging
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D4_Knowledge.shared_blackboard import SharedBlackboard
from directorates.D4_Knowledge.worker_agent import RoleBasedWorker

logger = logging.getLogger("aegis.directorates.D4_Knowledge")


class DirectorAgent:
    """
    Director Agent for D4 Knowledge team.
    
    Acts as the A2A handler for the entire D4 directorate.
    Receives tasks from D5 and coordinates worker agents to execute them.
    """
    
    def __init__(self, agent_id: Optional[str] = None):
        """
        Initialize Director Agent.
        
        Args:
            agent_id: Unique agent ID (generated if not provided)
        """
        self.agent_id = agent_id or f"director_{uuid.uuid4().hex[:8]}"
        self.blackboard = SharedBlackboard()
        self.workers: Dict[str, RoleBasedWorker] = {}
        self.created_at = datetime.now(timezone.utc)
        self.status = "IDLE"
        
        # Role templates (will be populated with actual handlers)
        self._role_templates: Dict[str, callable] = {}
        
        logger.info(f"Director Agent initialized: {self.agent_id}")
    
    def register_role_template(self, role: str, handler: callable) -> None:
        """
        Register a role template handler.
        
        Args:
            role: The role name (e.g., "graph_builder", "knowledge_indexer")
            handler: The function to execute for this role
        """
        self._role_templates[role] = handler
        logger.info(f"Director Agent registered role template: {role}")
    
    def handle_task(self, task: TaskAssignment) -> TaskResult:
        """
        Handle a task from D5 (A2A entry point).
        
        This is the main entry point - called by _handle_a2a_task.
        
        Args:
            task: The task assignment from D5
            
        Returns:
            TaskResult with aggregated results
        """
        self.status = "BUSY"
        logger.info(f"Director Agent received task: {task.task_id} - {task.objective}")
        
        try:
            # Write task to blackboard
            self.blackboard.write(
                key=f"mission_{task.mission_id}_task",
                value=task.model_dump(mode="json"),
                agent_id=self.agent_id,
                metadata={"status": "RECEIVED"}
            )
            
            # Analyze task and determine required roles
            required_roles = self._analyze_task(task)
            logger.info(f"Task requires roles: {required_roles}")
            
            # Spawn or assign workers
            workers = self._assign_workers(required_roles, task)
            
            # Distribute subtasks to workers
            results = self._distribute_tasks(workers, task)
            
            # Aggregate results
            final_result = self._aggregate_results(results, task)
            
            self.status = "IDLE"
            return final_result
            
        except Exception as e:
            logger.error(f"Director Agent task execution failed: {e}")
            self.status = "ERROR"
            
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D4_KNOWLEDGE,
                success=False,
                output={"error": str(e)},
                confidence=0.0
            )
    
    def _analyze_task(self, task: TaskAssignment) -> List[str]:
        """
        Analyze task and determine required roles.
        
        Args:
            task: The task to analyze
            
        Returns:
            List of required role names
        """
        # Simple heuristic analysis based on task objective
        objective = task.objective.lower()
        
        roles = []
        
        # Determine required roles based on task content
        if "graph" in objective or "network" in objective or "relationship" in objective:
            roles.append("graph_builder")
        
        if "index" in objective or "search" in objective or "catalog" in objective:
            roles.append("knowledge_indexer")
        
        if "relationship" in objective or "entity" in objective or "connection" in objective:
            roles.append("relationship_mapper")
        
        # Default to knowledge indexing if no specific type identified
        if not roles:
            roles.append("knowledge_indexer")
        
        return roles
    
    def _assign_workers(self, required_roles: List[str], task: TaskAssignment) -> List[RoleBasedWorker]:
        """
        Assign workers to handle the required roles.
        
        Args:
            required_roles: List of role names needed
            task: The task being processed
            
        Returns:
            List of assigned worker agents
        """
        assigned_workers = []
        
        for role in required_roles:
            # Try to find an available worker with this role
            worker = self._find_or_create_worker(role, task)
            
            if worker:
                assigned_workers.append(worker)
                logger.info(f"Assigned worker {worker.agent_id} to role: {role}")
            else:
                logger.warning(f"Could not assign worker for role: {role}")
        
        return assigned_workers
    
    def _find_or_create_worker(self, role: str, task: TaskAssignment) -> Optional[RoleBasedWorker]:
        """
        Find an existing worker or create a new one.
        
        Args:
            role: The role to assign
            task: The task context
            
        Returns:
            Worker agent or None if unavailable
        """
        # Try to find an idle worker
        for worker_id, worker in self.workers.items():
            if worker.status == "READY" or worker.status == "IDLE":
                worker.set_role(role)
                return worker
        
        # Create a new worker if needed
        if len(self.workers) < 10:  # Max 10 workers per mission
            new_worker = RoleBasedWorker(blackboard=self.blackboard)
            
            # Register all available role templates
            for role_name, handler in self._role_templates.items():
                new_worker.register_role_handler(role_name, handler)
            
            new_worker.set_role(role)
            self.workers[new_worker.agent_id] = new_worker
            
            logger.info(f"Created new worker: {new_worker.agent_id}")
            return new_worker
        
        return None
    
    def _distribute_tasks(self, workers: List[RoleBasedWorker], task: TaskAssignment) -> List[TaskResult]:
        """
        Distribute subtasks to workers.
        
        Args:
            workers: List of assigned workers
            task: The original task
            
        Returns:
            List of worker results
        """
        results = []
        
        # Simple distribution: each worker gets the full task
        # In a more sophisticated system, we'd split the task
        for worker in workers:
            result = worker.assign_task(task)
            results.append(result)
        
        return results
    
    def _aggregate_results(self, results: List[TaskResult], original_task: TaskAssignment) -> TaskResult:
        """
        Aggregate results from all workers.
        
        Args:
            results: List of worker results
            original_task: The original task assignment
            
        Returns:
            Aggregated TaskResult
        """
        # Combine all successful outputs
        combined_output = {}
        all_success = True
        avg_confidence = 0.0
        
        for result in results:
            if not result.success:
                all_success = False
            
            if result.output:
                combined_output.update(result.output)
            
            avg_confidence += result.confidence
        
        if results:
            avg_confidence = avg_confidence / len(results)
        
        # Write final result to blackboard
        self.blackboard.write(
            key=f"task_{original_task.task_id}_final",
            value=combined_output,
            agent_id=self.agent_id,
            metadata={"success": all_success, "confidence": avg_confidence}
        )
        
        return TaskResult(
            task_id=original_task.task_id,
            source=DirectorateID.D4_KNOWLEDGE,
            success=all_success,
            output=combined_output,
            confidence=avg_confidence
        )
    
    def cleanup_workers(self) -> None:
        """Clean up idle workers to free resources."""
        idle_workers = [
            worker_id for worker_id, worker in self.workers.items()
            if worker.status == "IDLE"
        ]
        
        for worker_id in idle_workers:
            worker = self.workers[worker_id]
            worker.reset()
            del self.workers[worker_id]
            logger.info(f"Cleaned up idle worker: {worker_id}")
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get Director Agent status.
        
        Returns:
            Dictionary with status information
        """
        return {
            "agent_id": self.agent_id,
            "status": self.status,
            "worker_count": len(self.workers),
            "role_templates": list(self._role_templates.keys()),
            "created_at": self.created_at.isoformat()
        }
