import logging
from typing import Any, List, Dict
from neo4j import GraphDatabase, Driver

logger = logging.getLogger("aegis.directorates.D4_Knowledge.neo4j_driver")

# Singleton embeddings backend
_embeddings_backend = None


def _get_embeddings_backend():
    """Get or create Embeddings backend singleton."""
    global _embeddings_backend
    if _embeddings_backend is None:
        from core.backends.embeddings_backend import EmbeddingsBackend
        _embeddings_backend = EmbeddingsBackend(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
    return _embeddings_backend

class AegisGraphStore:
    """
    D4 — Knowledge Graph Store using Neo4j.
    Handles relationship mapping between missions, reports, and entities.
    """

    def __init__(self, uri: str, user: str, password: str):
        self._uri = uri
        self._user = user
        self._password = password
        self._driver: Driver | None = None

    def connect(self):
        try:
            self._driver = GraphDatabase.driver(self._uri, auth=(self._user, self._password))
            self._driver.verify_connectivity()
            logger.info("Successfully connected to Neo4j Knowledge Graph.")
        except Exception as e:
            logger.error("Failed to connect to Neo4j: %s", e)
            self._driver = None

    def close(self):
        if self._driver:
            self._driver.close()

    def store_intelligence(self, mission_id: str, mission_objective: str, report_data: Dict[str, Any]):
        """
        Stores an intelligence packet and maps relationships.
        """
        if not self._driver:
            logger.warning("Neo4j driver not connected. Skipping graph storage.")
            return

        with self._driver.session() as session:
            session.execute_write(self._create_graph_nodes, mission_id, mission_objective, report_data)

    @staticmethod
    def _create_graph_nodes(tx, mission_id: str, objective: str, report: Dict[str, Any]):
        # 1. Create/Update Mission Node
        tx.run(
            "MERGE (m:Mission {id: $mission_id}) "
            "SET m.objective = $objective, m.updated_at = timestamp()",
            mission_id=mission_id, objective=objective
        )

        # 2. Create IntelligenceReport Node with embedding
        content = report.get("intelligence_report", "")
        confidence = report.get("confidence", 0.0)
        
        # Generate embedding for report content
        embeddings = _get_embeddings_backend()
        embedding_vector = None
        try:
            embedding_vector = embeddings.encode_text(content, batch_size=1)[0]
        except Exception as e:
            logger.warning("Failed to generate embedding: %s", e)
        
        # Create report with embedding if available
        if embedding_vector:
            tx.run(
                "CREATE (r:IntelligenceReport {id: apoc.create.uuid()}) "
                "SET r.content = $content, "
                "    r.confidence = $confidence, "
                "    r.timestamp = timestamp(), "
                "    r.embedding = $embedding "
                "WITH r, $mission_id as m_id "
                "MATCH (m:Mission {id: m_id}) "
                "CREATE (r)-[:BELONGS_TO]->(m)",
                content=content,
                confidence=confidence,
                embedding=embedding_vector,
                mission_id=mission_id
            )
        else:
            tx.run(
                "CREATE (r:IntelligenceReport {id: apoc.create.uuid()}) "
                "SET r.content = $content, "
                "    r.confidence = $confidence, "
                "    r.timestamp = timestamp() "
                "WITH r, $mission_id as m_id "
                "MATCH (m:Mission {id: m_id}) "
                "CREATE (r)-[:BELONGS_TO]->(m)",
                content=content,
                confidence=confidence,
                mission_id=mission_id
            )

        # 3. Process Entities and Mentions
        entities = report.get("entities", [])
        for ent in entities:
            name = ent.get("name")
            ent_type = ent.get("type", "CONCEPT")
            relevance = ent.get("relevance", 1.0)

            if not name:
                continue

            # Generate embedding for entity
            entity_embedding = None
            try:
                entity_embedding = embeddings.encode_text(name, batch_size=1)[0]
            except Exception as e:
                logger.warning("Failed to generate entity embedding: %s", e)

            # Merge Entity with embedding and create MENTIONS relationship
            if entity_embedding:
                tx.run(
                    "MATCH (r:IntelligenceReport) WHERE r.content = $content AND r.timestamp >= timestamp() - 1000 "
                    "MERGE (e:Entity {name: $name, type: $type}) "
                    "SET e.embedding = $embedding "
                    "CREATE (r)-[:MENTIONS {relevance: $relevance}]->(e)",
                    content=content,
                    name=name, type=ent_type, relevance=relevance, embedding=entity_embedding
                )
            else:
                tx.run(
                    "MATCH (r:IntelligenceReport) WHERE r.content = $content AND r.timestamp >= timestamp() - 1000 "
                    "MERGE (e:Entity {name: $name, type: $type}) "
                    "CREATE (r)-[:MENTIONS {relevance: $relevance}]->(e)",
                    content=content,
                    name=name, type=ent_type, relevance=relevance
                )
            
        logger.info("Graph processing complete for mission %s", mission_id)

    def semantic_search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Perform semantic search across intelligence reports using embeddings.
        
        Args:
            query: Search query text
            top_k: Number of top results to return
            
        Returns:
            List of matching reports with similarity scores
        """
        if not self._driver:
            logger.warning("Neo4j driver not connected. Skipping semantic search.")
            return []

        embeddings = _get_embeddings_backend()
        
        try:
            # Generate embedding for query
            query_embedding = embeddings.encode_text(query, batch_size=1)[0]
            
            # Perform similarity search using Neo4j
            with self._driver.session() as session:
                result = session.run(
                    """
                    MATCH (r:IntelligenceReport)
                    WHERE r.embedding IS NOT NULL
                    WITH r, gds.similarity.cosine(r.embedding, $query_embedding) AS similarity
                    ORDER BY similarity DESC
                    LIMIT $top_k
                    RETURN r.content AS content, r.confidence AS confidence, 
                           r.timestamp AS timestamp, similarity
                    """,
                    query_embedding=query_embedding,
                    top_k=top_k
                )
                
                results = []
                for record in result:
                    results.append({
                        "content": record["content"],
                        "confidence": record["confidence"],
                        "timestamp": record["timestamp"],
                        "similarity": record["similarity"]
                    })
                
                return results
                
        except Exception as e:
            logger.error("Semantic search failed: %s", e)
            return []
