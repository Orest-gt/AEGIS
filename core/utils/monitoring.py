"""
Monitoring and Logging Utility
==============================
Structured logging with traceability for AEGIS.

Following principles: Simple > Stable > Remember everything
"""

import logging
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from pathlib import Path

logger = logging.getLogger("aegis.core.utils.monitoring")


class TraceContext:
    """Thread-local trace context for tracking execution flow."""
    
    def __init__(self):
        self.trace_id: Optional[str] = None
        self.parent_span_id: Optional[str] = None
        self.span_id: Optional[str] = None
        self.directorate: Optional[str] = None
        self.agent_id: Optional[str] = None
        self.task_id: Optional[str] = None
        self.metadata: Dict[str, Any] = {}
    
    def start_trace(self, directorate: Optional[str] = None) -> str:
        """Start a new trace."""
        self.trace_id = str(uuid.uuid4())
        self.span_id = str(uuid.uuid4())
        self.parent_span_id = None
        self.directorate = directorate
        return self.trace_id
    
    def start_span(self, operation: str) -> str:
        """Start a new span within the current trace."""
        self.parent_span_id = self.span_id
        self.span_id = str(uuid.uuid4())
        self.metadata["operation"] = operation
        return self.span_id
    
    def end_span(self) -> None:
        """End the current span."""
        old_parent = self.parent_span_id
        self.span_id = self.parent_span_id
        self.parent_span_id = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert context to dictionary for logging."""
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "directorate": self.directorate,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "metadata": self.metadata,
        }


# Global trace context
_trace_context = TraceContext()


def get_trace_context() -> TraceContext:
    """Get the global trace context."""
    return _trace_context


def with_trace(
    directorate: Optional[str] = None,
    agent_id: Optional[str] = None,
    task_id: Optional[str] = None,
):
    """Decorator to add trace context to a function."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Save current context
            old_context = _trace_context.to_dict()
            
            # Set new context
            if not _trace_context.trace_id:
                _trace_context.start_trace(directorate)
            if directorate:
                _trace_context.directorate = directorate
            if agent_id:
                _trace_context.agent_id = agent_id
            if task_id:
                _trace_context.task_id = task_id
            
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                # Restore context
                _trace_context.__dict__.update(old_context)
        
        return wrapper
    return decorator


class StructuredLogger:
    """Structured logger with traceability."""
    
    def __init__(self, name: str, log_dir: str = "logs"):
        self.logger = logging.getLogger(name)
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Setup file handler
        self._setup_file_handler()
    
    def _setup_file_handler(self):
        """Setup file handler for structured logging."""
        log_file = self.log_dir / f"{self.logger.name}.log"
        
        handler = logging.FileHandler(log_file)
        handler.setLevel(logging.DEBUG)
        
        formatter = logging.Formatter(
            '%(asctime)s | %(levelname)s | %(name)s | %(message)s'
        )
        handler.setFormatter(formatter)
        
        self.logger.addHandler(handler)
    
    def _log(self, level: str, message: str, **kwargs):
        """Log with structured context."""
        context = _trace_context.to_dict()
        log_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "logger": self.logger.name,
            "message": message,
            "context": context,
            "data": kwargs,
        }
        
        # Log to file
        log_message = json.dumps(log_data)
        
        if level == "DEBUG":
            self.logger.debug(log_message)
        elif level == "INFO":
            self.logger.info(log_message)
        elif level == "WARNING":
            self.logger.warning(log_message)
        elif level == "ERROR":
            self.logger.error(log_message)
        elif level == "CRITICAL":
            self.logger.critical(log_message)
    
    def debug(self, message: str, **kwargs):
        self._log("DEBUG", message, **kwargs)
    
    def info(self, message: str, **kwargs):
        self._log("INFO", message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        self._log("WARNING", message, **kwargs)
    
    def error(self, message: str, **kwargs):
        self._log("ERROR", message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        self._log("CRITICAL", message, **kwargs)


def get_logger(name: str) -> StructuredLogger:
    """Get a structured logger instance."""
    return StructuredLogger(name)


class MetricsCollector:
    """Simple metrics collector for performance tracking."""
    
    def __init__(self):
        self.metrics: Dict[str, Any] = {
            "task_count": 0,
            "task_success_count": 0,
            "task_failure_count": 0,
            "directorates": {},
            "start_time": datetime.now(timezone.utc).isoformat(),
        }
    
    def record_task_start(self, directorate: str, task_id: str):
        """Record task start."""
        self.metrics["task_count"] += 1
        
        if directorate not in self.metrics["directorates"]:
            self.metrics["directorates"][directorate] = {
                "task_count": 0,
                "success_count": 0,
                "failure_count": 0,
            }
        
        self.metrics["directorates"][directorate]["task_count"] += 1
    
    def record_task_success(self, directorate: str):
        """Record task success."""
        self.metrics["task_success_count"] += 1
        if directorate in self.metrics["directorates"]:
            self.metrics["directorates"][directorate]["success_count"] += 1
    
    def record_task_failure(self, directorate: str):
        """Record task failure."""
        self.metrics["task_failure_count"] += 1
        if directorate in self.metrics["directorates"]:
            self.metrics["directorates"][directorate]["failure_count"] += 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics."""
        self.metrics["end_time"] = datetime.now(timezone.utc).isoformat()
        return self.metrics


# Global metrics collector
_metrics_collector = MetricsCollector()


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector."""
    return _metrics_collector
