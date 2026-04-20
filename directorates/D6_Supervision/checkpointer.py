"""
D6 — Supervision & Recovery: Checkpoint Store
=================================================
SQLite-backed checkpoint persistence for agent state recovery.

Each checkpoint stores:
  - agent_id: Which agent's state is being saved
  - checkpoint_id: Unique identifier for this snapshot
  - state_data: JSON-serialized agent state
  - timestamp: When the snapshot was taken

On agent crash, D6 can restore from the most recent checkpoint
to avoid losing progress.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

logger = logging.getLogger("aegis.directorates.D6_Supervision.checkpointer")

_DB_PATH = Path("state/d6_checkpoints.db")

# LangGraph checkpointer integration
try:
    from langgraph.checkpoint.sqlite import SqliteSaver
    LANGGRAPH_CHECKPOINTER_AVAILABLE = True
except ImportError:
    LANGGRAPH_CHECKPOINTER_AVAILABLE = False
    logger.warning("LangGraph SqliteSaver not available - using native checkpoint store only")


class Checkpoint(BaseModel):
    """A single agent state snapshot."""
    checkpoint_id: str
    agent_id: str
    directorate: str
    state_data: dict[str, Any]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    description: str = ""


class CheckpointStore:
    """
    SQLite-backed checkpoint storage.

    Stores agent state snapshots for crash recovery.
    Each agent can have multiple checkpoints; restoration always
    picks the most recent one.
    
    Also provides LangGraph SqliteSaver for stateful workflow checkpointing.
    """

    def __init__(self, db_path: Path | None = None):
        self._db_path = db_path or _DB_PATH
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        
        # LangGraph checkpointer
        self._langgraph_checkpointer = None
        if LANGGRAPH_CHECKPOINTER_AVAILABLE:
            try:
                self._langgraph_checkpointer = SqliteSaver.from_conn_string(str(self._db_path))
                logger.info("D6 LangGraph SqliteSaver initialized")
            except Exception as e:
                logger.error("Failed to initialize LangGraph SqliteSaver: %s", e)
        
        logger.info("D6 CheckpointStore initialized at %s", self._db_path)

    def _init_schema(self) -> None:
        """Create the checkpoints table if it doesn't exist."""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS checkpoints (
                checkpoint_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                directorate TEXT NOT NULL,
                state_data TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                description TEXT DEFAULT ''
            )
        """)
        self._conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_agent_time
            ON checkpoints (agent_id, timestamp DESC)
        """)
        self._conn.commit()

    def save(self, checkpoint: Checkpoint) -> str:
        """
        Save a checkpoint. Returns the checkpoint_id.
        """
        self._conn.execute(
            """INSERT OR REPLACE INTO checkpoints
               (checkpoint_id, agent_id, directorate, state_data, timestamp, description)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                checkpoint.checkpoint_id,
                checkpoint.agent_id,
                checkpoint.directorate,
                json.dumps(checkpoint.state_data),
                checkpoint.timestamp.isoformat(),
                checkpoint.description,
            ),
        )
        self._conn.commit()
        logger.info(
            "D6 checkpoint saved | agent=%s | id=%s",
            checkpoint.agent_id, checkpoint.checkpoint_id,
        )
        return checkpoint.checkpoint_id

    def load_latest(self, agent_id: str) -> Checkpoint | None:
        """Load the most recent checkpoint for an agent."""
        row = self._conn.execute(
            """SELECT * FROM checkpoints
               WHERE agent_id = ?
               ORDER BY timestamp DESC
               LIMIT 1""",
            (agent_id,),
        ).fetchone()

        if row is None:
            return None

        return Checkpoint(
            checkpoint_id=row["checkpoint_id"],
            agent_id=row["agent_id"],
            directorate=row["directorate"],
            state_data=json.loads(row["state_data"]),
            timestamp=datetime.fromisoformat(row["timestamp"]),
            description=row["description"],
        )

    def load_by_id(self, checkpoint_id: str) -> Checkpoint | None:
        """Load a specific checkpoint by ID."""
        row = self._conn.execute(
            "SELECT * FROM checkpoints WHERE checkpoint_id = ?",
            (checkpoint_id,),
        ).fetchone()

        if row is None:
            return None

        return Checkpoint(
            checkpoint_id=row["checkpoint_id"],
            agent_id=row["agent_id"],
            directorate=row["directorate"],
            state_data=json.loads(row["state_data"]),
            timestamp=datetime.fromisoformat(row["timestamp"]),
            description=row["description"],
        )

    def list_checkpoints(self, agent_id: str, limit: int = 10) -> list[dict[str, Any]]:
        """List recent checkpoints for an agent (metadata only, no state_data)."""
        rows = self._conn.execute(
            """SELECT checkpoint_id, agent_id, directorate, timestamp, description
               FROM checkpoints
               WHERE agent_id = ?
               ORDER BY timestamp DESC
               LIMIT ?""",
            (agent_id, limit),
        ).fetchall()

        return [dict(row) for row in rows]

    def delete_old(self, agent_id: str, keep: int = 5) -> int:
        """
        Prune old checkpoints for an agent, keeping only the N most recent.
        Returns the number of deleted checkpoints.
        """
        # Get the IDs to keep
        keep_ids = self._conn.execute(
            """SELECT checkpoint_id FROM checkpoints
               WHERE agent_id = ?
               ORDER BY timestamp DESC
               LIMIT ?""",
            (agent_id, keep),
        ).fetchall()

        keep_set = {row["checkpoint_id"] for row in keep_ids}
        if not keep_set:
            return 0

        placeholders = ",".join("?" * len(keep_set))
        cursor = self._conn.execute(
            f"""DELETE FROM checkpoints
                WHERE agent_id = ? AND checkpoint_id NOT IN ({placeholders})""",
            [agent_id] + list(keep_set),
        )
        self._conn.commit()
        deleted = cursor.rowcount
        if deleted > 0:
            logger.info("D6 pruned %d old checkpoints for agent=%s", deleted, agent_id)
        return deleted

    def get_stats(self) -> dict[str, Any]:
        """Return checkpoint store statistics."""
        total = self._conn.execute("SELECT COUNT(*) FROM checkpoints").fetchone()[0]
        agents = self._conn.execute(
            "SELECT DISTINCT agent_id FROM checkpoints"
        ).fetchall()
        return {
            "total_checkpoints": total,
            "tracked_agents": [row["agent_id"] for row in agents],
            "db_path": str(self._db_path),
        }

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()
        if self._langgraph_checkpointer:
            self._langgraph_checkpointer.close()

    def get_langgraph_checkpointer(self):
        """
        Get the LangGraph SqliteSaver checkpointer for use with StateGraph.
        
        Returns:
            SqliteSaver instance or None if LangGraph is unavailable
        """
        return self._langgraph_checkpointer
