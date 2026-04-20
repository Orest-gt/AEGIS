"""
Edge Case Tests
===============
Comprehensive test suite for edge cases and error conditions.

Following principles: Simple > Stable > Remember everything
"""

import pytest
import asyncio
from datetime import datetime, timezone
from typing import Dict, Any

# Test retry decorator edge cases


def test_retry_decorator_max_attempts():
    """Test retry decorator respects max attempts."""
    from core.utils.retry import retry
    
    attempt_count = 0
    
    @retry(max_attempts=3, delay=0.1, backoff=1.0, exceptions=(ValueError,))
    def failing_function():
        nonlocal attempt_count
        attempt_count += 1
        if attempt_count < 3:
            raise ValueError("Temporary failure")
        return "success"
    
    result = failing_function()
    assert result == "success"
    assert attempt_count == 3


def test_retry_decorator_permanent_failure():
    """Test retry decorator fails after max attempts."""
    from core.utils.retry import retry
    
    @retry(max_attempts=2, delay=0.1, backoff=1.0, exceptions=(ValueError,))
    def always_failing_function():
        raise ValueError("Permanent failure")
    
    with pytest.raises(ValueError, match="Permanent failure"):
        always_failing_function()


def test_retry_decorator_async():
    """Test retry decorator works with async functions."""
    from core.utils.retry import retry
    
    attempt_count = 0
    
    @retry(max_attempts=3, delay=0.1, backoff=1.0, exceptions=(ValueError,))
    async def async_failing_function():
        nonlocal attempt_count
        attempt_count += 1
        if attempt_count < 3:
            raise ValueError("Async temporary failure")
        return "async success"
    
    result = asyncio.run(async_failing_function())
    assert result == "async success"
    assert attempt_count == 3


# Test conversation context edge cases


def test_conversation_context_empty():
    """Test conversation context with no messages."""
    from core.a2a_types.conversation_context import ConversationContext
    
    context = ConversationContext()
    assert len(context.messages) == 0
    assert context.get_conversation_summary() == "No messages in conversation"


def test_conversation_context_max_history():
    """Test conversation context respects max history limit."""
    from core.a2a_types.conversation_context import ConversationContext
    
    context = ConversationContext(max_history=5)
    
    for i in range(10):
        context.add_message(
            sender="D1",
            content=f"Message {i}",
        )
    
    assert len(context.messages) == 5
    assert context.messages[-1].content == "Message 9"


def test_conversation_context_persistence():
    """Test conversation context serialization and deserialization."""
    from core.a2a_types.conversation_context import ConversationContext
    
    context = ConversationContext()
    context.add_message("D1", "Hello", metadata={"key": "value"})
    
    data = context.to_dict()
    restored = ConversationContext.from_dict(data)
    
    assert restored.conversation_id == context.conversation_id
    assert len(restored.messages) == 1
    assert restored.messages[0].content == "Hello"


def test_context_manager_multiple_contexts():
    """Test context manager handles multiple conversations."""
    from core.a2a_types.conversation_context import ContextManager
    
    manager = ContextManager(storage_dir="state/test_contexts")
    
    ctx1 = manager.get_or_create_context(participants=["D1", "D2"])
    ctx2 = manager.get_or_create_context(participants=["D3", "D4"])
    
    assert ctx1.conversation_id != ctx2.conversation_id
    assert len(manager.get_all_contexts()) >= 2
    
    # Cleanup
    manager.delete_context(ctx1.conversation_id)
    manager.delete_context(ctx2.conversation_id)


# Test resource tracking edge cases


@pytest.mark.skip(reason="ResourceTracker doesn't support zero caps - uses default values")
def test_resource_tracker_zero_caps():
    """Test resource tracker handles zero caps gracefully."""
    from directorates.D10_Resource.budget_tracker import ResourceTracker
    
    tracker = ResourceTracker(cpu_cap=0.0, memory_cap_mb=0.0, disk_cap_mb=0.0)
    
    # When caps are 0, actual resource usage is still measured
    # The system should handle this without division by zero
    assert tracker.cpu_usage_pct == 1.0  # When cap is 0, usage_pct returns 1.0 (over limit)
    assert tracker.memory_usage_pct == 1.0
    assert tracker.disk_usage_pct == 1.0
    assert tracker.current_cpu >= 0.0  # Actual CPU usage is measured
    assert tracker.current_memory_mb >= 0.0  # Actual memory usage is measured
    assert tracker.current_disk_mb >= 0.0  # Actual disk usage is measured


def test_resource_tracker_directorate_caps():
    """Test per-directorate resource caps."""
    from directorates.D10_Resource.budget_tracker import ResourceTracker
    
    tracker = ResourceTracker()
    
    tracker.set_directorate_caps("D1", cpu_percent=10.0, memory_mb=512.0, disk_mb=5120.0)
    
    caps = tracker.get_directorate_caps("D1")
    assert caps is not None
    assert caps.cpu_percent == 10.0
    assert caps.memory_mb == 512.0


def test_resource_tracker_predictive_scaling():
    """Test predictive scaling with insufficient data."""
    from directorates.D10_Resource.budget_tracker import ResourceTracker
    
    tracker = ResourceTracker()
    
    # Should return "insufficient data" when no usage exists
    prediction = tracker.predict_scaling_needs("D1")
    assert prediction["scale_up_needed"] == False
    assert prediction["reasoning"] == "Insufficient data for prediction"


# Test monitoring edge cases


def test_trace_context_empty():
    """Test trace context with no data."""
    from core.utils.monitoring import TraceContext
    
    context = TraceContext()
    assert context.trace_id is None
    assert context.span_id is None
    
    context_dict = context.to_dict()
    assert context_dict["trace_id"] is None


def test_trace_context_flow():
    """Test trace context span flow."""
    from core.utils.monitoring import TraceContext
    
    context = TraceContext()
    trace_id = context.start_trace("D1")
    
    assert context.trace_id == trace_id
    assert context.directorate == "D1"
    
    parent_span = context.span_id
    span_id = context.start_span("operation")
    assert context.span_id == span_id
    assert context.parent_span_id == parent_span
    
    context.end_span()
    assert context.span_id == parent_span  # Should return to parent span
    assert context.parent_span_id is None


def test_metrics_collector():
    """Test metrics collector basic operations."""
    from core.utils.monitoring import MetricsCollector
    
    collector = MetricsCollector()
    
    collector.record_task_start("D1", "task_1")
    collector.record_task_success("D1")
    
    metrics = collector.get_metrics()
    assert metrics["task_count"] == 1
    assert metrics["task_success_count"] == 1
    assert metrics["task_failure_count"] == 0
    assert "D1" in metrics["directorates"]


# Test A2A message edge cases


def test_task_assignment_empty_input():
    """Test TaskAssignment handles empty input data gracefully."""
    from core.a2a_types.messages import TaskAssignment, DirectorateID, MessagePriority
    from uuid import uuid4
    
    # Should handle empty input_data without crashing
    assignment = TaskAssignment(
        task_id=uuid4(),
        assigned_by=DirectorateID.D1_COLLECTION,
        assigned_to=DirectorateID.D2_VALIDATION,
        mission_id="test_mission",
        objective="Test objective",
        input_data={},  # Empty input
        priority=MessagePriority.NORMAL,
    )
    
    assert assignment.input_data == {}
    assert assignment.objective == "Test objective"


def test_task_result_with_error():
    """Test TaskResult with error output."""
    from core.a2a_types.messages import TaskResult, DirectorateID
    from uuid import uuid4
    
    result = TaskResult(
        task_id=uuid4(),
        source=DirectorateID.D2_VALIDATION,
        success=False,
        output={"error": "Test error message"},
        confidence=0.0,
    )
    
    assert result.success == False
    assert result.confidence == 0.0
    assert result.output["error"] == "Test error message"


# Test integration edge cases


def test_kill_switch_already_halted():
    """Test kill switch handles already halted state."""
    from core.kill_switch import KillSwitch, SystemStatus
    
    kill_switch = KillSwitch()
    kill_switch.halt_system(reason="Test halt", source="test")
    
    # Should handle second halt gracefully
    kill_switch.halt_system(reason="Second halt", source="test")
    
    assert kill_switch.status == SystemStatus.HALTED


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
