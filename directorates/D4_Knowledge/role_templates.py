"""
D4 Role Templates
=================
Role templates and handlers for D4 worker agents.

Defines the standard roles for D4 Knowledge workers:
- graph_builder: Builds knowledge graphs from entities and relationships
- knowledge_indexer: Indexes knowledge for search and retrieval
- relationship_mapper: Maps relationships between entities
"""

import logging
from typing import Any, Dict

from core.a2a_types.messages import TaskAssignment, TaskResult, DirectorateID
from directorates.D4_Knowledge.worker_agent import WorkerAgent

logger = logging.getLogger("aegis.directorates.D4_Knowledge")


def graph_builder_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'graph_builder' role.
    
    Builds knowledge graphs from entities and relationships extracted from intelligence.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with graph building results
    """
    logger.info(f"Graph builder agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        entities = input_data.get("entities", [])
        
        if not entities:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D4_KNOWLEDGE,
                success=False,
                output={"error": "No entities provided for graph building"},
                confidence=0.0
            )
        
        # Build graph structure
        nodes = []
        edges = []
        
        for entity in entities:
            nodes.append({
                "id": entity.get("name", ""),
                "type": entity.get("type", "UNKNOWN"),
                "relevance": entity.get("relevance", 0.5)
            })
        
        # Create edges based on entity relationships
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                # Stub relationship detection
                edges.append({
                    "source": nodes[i]["id"],
                    "target": nodes[j]["id"],
                    "type": "RELATED",
                    "confidence": 0.3
                })
        
        graph = {
            "nodes": nodes,
            "edges": edges,
            "node_count": len(nodes),
            "edge_count": len(edges)
        }
        
        logger.info(f"Graph builder agent {agent.agent_id} completed | nodes={len(nodes)}, edges={len(edges)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D4_KNOWLEDGE,
            success=True,
            output={"graph": graph},
            confidence=0.7
        )
        
    except Exception as e:
        logger.error(f"Graph builder handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D4_KNOWLEDGE,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def knowledge_indexer_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'knowledge_indexer' role.
    
    Indexes knowledge for search and retrieval.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with indexing results
    """
    logger.info(f"Knowledge indexer agent {agent.agent_id} executing task: {task.task_id}")
    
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
                source=DirectorateID.D4_KNOWLEDGE,
                success=False,
                output={"error": "No intelligence provided for indexing"},
                confidence=0.0
            )
        
        # Index the intelligence
        indexed_items = []
        
        # Index key findings
        key_findings = intelligence.get("key_findings", [])
        for i, finding in enumerate(key_findings):
            indexed_items.append({
                "id": f"finding_{i}",
                "type": "finding",
                "content": finding,
                "tags": ["intelligence", "finding"]
            })
        
        # Index entities
        entities = intelligence.get("entities", [])
        for entity in entities:
            indexed_items.append({
                "id": f"entity_{entity.get('name', '')}",
                "type": "entity",
                "content": entity.get("name", ""),
                "tags": [entity.get("type", "UNKNOWN")]
            })
        
        # Index report
        report = intelligence.get("intelligence_report", "")
        if report:
            indexed_items.append({
                "id": "report_0",
                "type": "report",
                "content": report,
                "tags": ["intelligence", "report"]
            })
        
        index_result = {
            "indexed_items": indexed_items,
            "total_items": len(indexed_items),
            "index_id": f"index_{task.task_id}"
        }
        
        logger.info(f"Knowledge indexer agent {agent.agent_id} completed | indexed_items={len(indexed_items)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D4_KNOWLEDGE,
            success=True,
            output=index_result,
            confidence=0.8
        )
        
    except Exception as e:
        logger.error(f"Knowledge indexer handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D4_KNOWLEDGE,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


def relationship_mapper_handler(task: TaskAssignment, agent: WorkerAgent) -> TaskResult:
    """
    Handler for the 'relationship_mapper' role.
    
    Maps relationships between entities in the intelligence.
    
    Args:
        task: The task assignment
        agent: The worker agent executing this handler
        
    Returns:
        TaskResult with relationship mapping results
    """
    logger.info(f"Relationship mapper agent {agent.agent_id} executing task: {task.task_id}")
    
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
        
        entities = input_data.get("entities", [])
        
        if not entities:
            return TaskResult(
                task_id=task.task_id,
                source=DirectorateID.D4_KNOWLEDGE,
                success=False,
                output={"error": "No entities provided for relationship mapping"},
                confidence=0.0
            )
        
        # Map relationships between entities
        relationships = []
        
        for i in range(len(entities)):
            for j in range(i + 1, len(entities)):
                entity1 = entities[i]
                entity2 = entities[j]
                
                # Stub relationship detection
                relationship = {
                    "source": entity1.get("name", ""),
                    "source_type": entity1.get("type", "UNKNOWN"),
                    "target": entity2.get("name", ""),
                    "target_type": entity2.get("type", "UNKNOWN"),
                    "relationship_type": "RELATED",
                    "confidence": 0.4
                }
                
                relationships.append(relationship)
        
        mapping_result = {
            "relationships": relationships,
            "total_relationships": len(relationships),
            "entity_count": len(entities)
        }
        
        logger.info(f"Relationship mapper agent {agent.agent_id} completed | relationships={len(relationships)}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D4_KNOWLEDGE,
            success=True,
            output=mapping_result,
            confidence=0.6
        )
        
    except Exception as e:
        logger.error(f"Relationship mapper handler failed: {e}")
        
        return TaskResult(
            task_id=task.task_id,
            source=DirectorateID.D4_KNOWLEDGE,
            success=False,
            output={"error": str(e)},
            confidence=0.0
        )


# Dictionary of available role templates
ROLE_TEMPLATES = {
    "graph_builder": graph_builder_handler,
    "knowledge_indexer": knowledge_indexer_handler,
    "relationship_mapper": relationship_mapper_handler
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
