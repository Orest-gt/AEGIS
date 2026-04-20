"""
Agent Team Architecture Tests
==============================
Tests for the new Agent Team architecture components.

Tests:
- Shared Blackboard functionality
- Worker Agent base classes
- Director Agent coordination
- Role template handlers
"""

import pytest
from directorates.D3_Analysis.shared_blackboard import SharedBlackboard
from directorates.D3_Analysis.worker_agent import WorkerAgent, RoleBasedWorker
from directorates.D3_Analysis.director_agent import DirectorAgent
from directorates.D3_Analysis.role_templates import ROLE_TEMPLATES
from directorates.D4_Knowledge.shared_blackboard import SharedBlackboard as D4SharedBlackboard
from directorates.D4_Knowledge.worker_agent import WorkerAgent as D4WorkerAgent, RoleBasedWorker as D4RoleBasedWorker
from directorates.D4_Knowledge.director_agent import DirectorAgent as D4DirectorAgent
from directorates.D4_Knowledge.role_templates import ROLE_TEMPLATES as D4_ROLE_TEMPLATES
from directorates.D5_Orchestration.shared_blackboard import SharedBlackboard as D5SharedBlackboard
from directorates.D5_Orchestration.worker_agent import WorkerAgent as D5WorkerAgent, RoleBasedWorker as D5RoleBasedWorker
from directorates.D5_Orchestration.director_agent import DirectorAgent as D5DirectorAgent
from directorates.D5_Orchestration.role_templates import ROLE_TEMPLATES as D5_ROLE_TEMPLATES
from directorates.D7_Communication.shared_blackboard import SharedBlackboard as D7SharedBlackboard
from directorates.D7_Communication.worker_agent import WorkerAgent as D7WorkerAgent, RoleBasedWorker as D7RoleBasedWorker
from directorates.D7_Communication.director_agent import DirectorAgent as D7DirectorAgent
from directorates.D7_Communication.role_templates import ROLE_TEMPLATES as D7_ROLE_TEMPLATES
from directorates.D8_Dissemination.shared_blackboard import SharedBlackboard as D8SharedBlackboard
from directorates.D8_Dissemination.worker_agent import WorkerAgent as D8WorkerAgent, RoleBasedWorker as D8RoleBasedWorker
from directorates.D8_Dissemination.director_agent import DirectorAgent as D8DirectorAgent
from directorates.D8_Dissemination.role_templates import ROLE_TEMPLATES as D8_ROLE_TEMPLATES
from directorates.D9_Counterintelligence.shared_blackboard import SharedBlackboard as D9SharedBlackboard
from directorates.D9_Counterintelligence.worker_agent import WorkerAgent as D9WorkerAgent, RoleBasedWorker as D9RoleBasedWorker
from directorates.D9_Counterintelligence.director_agent import DirectorAgent as D9DirectorAgent
from directorates.D9_Counterintelligence.role_templates import ROLE_TEMPLATES as D9_ROLE_TEMPLATES
from directorates.D11_Command.shared_blackboard import SharedBlackboard as D11SharedBlackboard
from directorates.D11_Command.worker_agent import WorkerAgent as D11WorkerAgent, RoleBasedWorker as D11RoleBasedWorker
from directorates.D11_Command.director_agent import DirectorAgent as D11DirectorAgent
from directorates.D11_Command.role_templates import ROLE_TEMPLATES as D11_ROLE_TEMPLATES
from directorates.D12_HITL.shared_blackboard import SharedBlackboard as D12SharedBlackboard
from directorates.D12_HITL.worker_agent import WorkerAgent as D12WorkerAgent, RoleBasedWorker as D12RoleBasedWorker
from directorates.D12_HITL.director_agent import DirectorAgent as D12DirectorAgent
from directorates.D12_HITL.role_templates import ROLE_TEMPLATES as D12_ROLE_TEMPLATES
from directorates.D13_RDE.shared_blackboard import SharedBlackboard as D13SharedBlackboard
from directorates.D13_RDE.worker_agent import WorkerAgent as D13WorkerAgent, RoleBasedWorker as D13RoleBasedWorker
from directorates.D13_RDE.director_agent import DirectorAgent as D13DirectorAgent
from directorates.D13_RDE.role_templates import ROLE_TEMPLATES as D13_ROLE_TEMPLATES
from core.a2a_types.messages import TaskAssignment, DirectorateID, MessagePriority


def test_d3_shared_blackboard():
    """Test D3 Shared Blackboard basic operations."""
    print("\n" + "="*80)
    print("TEST: D3 Shared Blackboard")
    print("="*80)
    
    bb = SharedBlackboard()
    
    # Test write and read
    bb.write("test_key", {"value": 42}, "test_agent")
    result = bb.read("test_key")
    assert result == {"value": 42}, "Write/read failed"
    print("✅ Write/read works")
    
    # Test has_key
    assert bb.has_key("test_key"), "has_key failed"
    assert not bb.has_key("nonexistent"), "has_key should return False for nonexistent key"
    print("✅ has_key works")
    
    # Test delete
    assert bb.delete("test_key"), "delete failed"
    assert not bb.has_key("test_key"), "Key should be deleted"
    print("✅ delete works")
    
    # Test list_keys
    bb.write("key1", "value1", "agent1")
    bb.write("key2", "value2", "agent2")
    keys = bb.list_keys()
    assert len(keys) == 2, f"Expected 2 keys, got {len(keys)}"
    print("✅ list_keys works")
    
    # Test clear
    bb.clear()
    assert len(bb.list_keys()) == 0, "Clear failed"
    print("✅ clear works")
    
    print("\n✅ D3 Shared Blackboard test PASSED")


def test_d3_worker_agent():
    """Test D3 Worker Agent basic functionality."""
    print("\n" + "="*80)
    print("TEST: D3 Worker Agent")
    print("="*80)
    
    bb = SharedBlackboard()
    agent = RoleBasedWorker(agent_id="test_worker", blackboard=bb)
    
    # Test initialization
    assert agent.agent_id == "test_worker", "Agent ID mismatch"
    assert agent.status == "IDLE", "Initial status should be IDLE"
    print("✅ Agent initialization works")
    
    # Test role assignment
    agent.set_role("image_analyzer")
    assert agent.role == "image_analyzer", "Role assignment failed"
    assert agent.status == "READY", "Status should be READY after role assignment"
    print("✅ Role assignment works")
    
    # Test state management
    agent.update_state("test_key", "test_value")
    assert agent.state["test_key"] == "test_value", "State update failed"
    print("✅ State management works")
    
    # Test reset
    agent.reset()
    assert agent.status == "IDLE", "Status should be IDLE after reset"
    assert len(agent.state) == 0, "State should be empty after reset"
    print("✅ Reset works")
    
    print("\n✅ D3 Worker Agent test PASSED")


def test_d3_director_agent():
    """Test D3 Director Agent basic functionality."""
    print("\n" + "="*80)
    print("TEST: D3 Director Agent")
    print("="*80)
    
    director = DirectorAgent(agent_id="test_director")
    
    # Test initialization
    assert director.agent_id == "test_director", "Director ID mismatch"
    assert director.status == "IDLE", "Initial status should be IDLE"
    print("✅ Director initialization works")
    
    # Test role template registration
    for role_name, handler in ROLE_TEMPLATES.items():
        director.register_role_template(role_name, handler)
    assert len(director._role_templates) == len(ROLE_TEMPLATES), "Role template registration failed"
    print(f"✅ Registered {len(ROLE_TEMPLATES)} role templates")
    
    # Test status
    status = director.get_status()
    assert status["agent_id"] == "test_director", "Status agent_id mismatch"
    assert status["worker_count"] == 0, "Initial worker count should be 0"
    print("✅ Director status works")
    
    print("\n✅ D3 Director Agent test PASSED")


def test_d3_role_templates():
    """Test D3 role template handlers."""
    print("\n" + "="*80)
    print("TEST: D3 Role Templates")
    print("="*80)
    
    bb = SharedBlackboard()
    agent = RoleBasedWorker(agent_id="test_role_agent", blackboard=bb)
    
    # Test each role template handler
    for role_name, handler in ROLE_TEMPLATES.items():
        agent.register_role_handler(role_name, handler)
        
        # Create a simple task
        task = TaskAssignment(
            assigned_by=DirectorateID.D5_ORCHESTRATION,
            assigned_to=DirectorateID.D3_ANALYSIS,
            mission_id="test_mission",
            objective=f"Test {role_name}",
            priority=MessagePriority.NORMAL,
            input_data={"test": "data"}
        )
        
        agent.set_role(role_name)
        result = agent._execute_task(task)
        
        # Verify result structure
        assert result.task_id == task.task_id, "Task ID mismatch"
        assert result.source == DirectorateID.D3_ANALYSIS, "Source mismatch"
        assert isinstance(result.output, dict), "Output should be a dict"
        assert isinstance(result.confidence, float), "Confidence should be a float"
        
        print(f"✅ {role_name} handler works")
    
    print("\n✅ D3 Role Templates test PASSED")


def test_d3_end_to_end_director_delegation():
    """Test D3 Director Agent end-to-end task delegation."""
    print("\n" + "="*80)
    print("TEST: D3 Director Agent End-to-End Delegation")
    print("="*80)
    
    director = DirectorAgent()
    
    # Register role templates
    for role_name, handler in ROLE_TEMPLATES.items():
        director.register_role_template(role_name, handler)
    
    # Create a task
    task = TaskAssignment(
        assigned_by=DirectorateID.D5_ORCHESTRATION,
        assigned_to=DirectorateID.D3_ANALYSIS,
        mission_id="test_e2e_mission",
        objective="Analyze test data",
        priority=MessagePriority.NORMAL,
        input_data={"test": "data"}
    )
    
    # Handle task through Director Agent
    result = director.handle_task(task)
    
    # Verify result
    assert result.task_id == task.task_id, "Task ID mismatch"
    assert result.source == DirectorateID.D3_ANALYSIS, "Source mismatch"
    assert isinstance(result.output, dict), "Output should be a dict"
    
    # Check if workers were created
    assert len(director.workers) > 0, "Director should have created workers"
    print(f"✅ Director created {len(director.workers)} workers")
    
    # Check blackboard has data
    assert len(director.blackboard.list_keys()) > 0, "Blackboard should have data"
    print(f"✅ Blackboard has {len(director.blackboard.list_keys())} entries")
    
    print("\n✅ D3 Director Agent End-to-End test PASSED")


def test_d4_shared_blackboard():
    """Test D4 Shared Blackboard basic operations."""
    print("\n" + "="*80)
    print("TEST: D4 Shared Blackboard")
    print("="*80)
    
    bb = D4SharedBlackboard()
    
    # Test write and read
    bb.write("test_key", {"value": 42}, "test_agent")
    result = bb.read("test_key")
    assert result == {"value": 42}, "Write/read failed"
    print("✅ Write/read works")
    
    # Test has_key
    assert bb.has_key("test_key"), "has_key failed"
    assert not bb.has_key("nonexistent"), "has_key should return False for nonexistent key"
    print("✅ has_key works")
    
    # Test delete
    assert bb.delete("test_key"), "delete failed"
    assert not bb.has_key("test_key"), "Key should be deleted"
    print("✅ delete works")
    
    # Test list_keys
    bb.write("key1", "value1", "agent1")
    bb.write("key2", "value2", "agent2")
    keys = bb.list_keys()
    assert len(keys) == 2, f"Expected 2 keys, got {len(keys)}"
    print("✅ list_keys works")
    
    # Test clear
    bb.clear()
    assert len(bb.list_keys()) == 0, "Clear failed"
    print("✅ clear works")
    
    print("\n✅ D4 Shared Blackboard test PASSED")


def test_d4_worker_agent():
    """Test D4 Worker Agent basic functionality."""
    print("\n" + "="*80)
    print("TEST: D4 Worker Agent")
    print("="*80)
    
    bb = D4SharedBlackboard()
    agent = D4RoleBasedWorker(agent_id="test_worker", blackboard=bb)
    
    # Test initialization
    assert agent.agent_id == "test_worker", "Agent ID mismatch"
    assert agent.status == "IDLE", "Initial status should be IDLE"
    print("✅ Agent initialization works")
    
    # Test role assignment
    agent.set_role("graph_builder")
    assert agent.role == "graph_builder", "Role assignment failed"
    assert agent.status == "READY", "Status should be READY after role assignment"
    print("✅ Role assignment works")
    
    # Test state management
    agent.update_state("test_key", "test_value")
    assert agent.state["test_key"] == "test_value", "State update failed"
    print("✅ State management works")
    
    # Test reset
    agent.reset()
    assert agent.status == "IDLE", "Status should be IDLE after reset"
    assert len(agent.state) == 0, "State should be empty after reset"
    print("✅ Reset works")
    
    print("\n✅ D4 Worker Agent test PASSED")


def test_d4_director_agent():
    """Test D4 Director Agent basic functionality."""
    print("\n" + "="*80)
    print("TEST: D4 Director Agent")
    print("="*80)
    
    director = D4DirectorAgent(agent_id="test_director")
    
    # Test initialization
    assert director.agent_id == "test_director", "Director ID mismatch"
    assert director.status == "IDLE", "Initial status should be IDLE"
    print("✅ Director initialization works")
    
    # Test role template registration
    for role_name, handler in D4_ROLE_TEMPLATES.items():
        director.register_role_template(role_name, handler)
    assert len(director._role_templates) == len(D4_ROLE_TEMPLATES), "Role template registration failed"
    print(f"✅ Registered {len(D4_ROLE_TEMPLATES)} role templates")
    
    # Test status
    status = director.get_status()
    assert status["agent_id"] == "test_director", "Status agent_id mismatch"
    assert status["worker_count"] == 0, "Initial worker count should be 0"
    print("✅ Director status works")
    
    print("\n✅ D4 Director Agent test PASSED")


def test_d4_role_templates():
    """Test D4 role template handlers."""
    print("\n" + "="*80)
    print("TEST: D4 Role Templates")
    print("="*80)
    
    bb = D4SharedBlackboard()
    agent = D4RoleBasedWorker(agent_id="test_role_agent", blackboard=bb)
    
    # Test each role template handler
    for role_name, handler in D4_ROLE_TEMPLATES.items():
        agent.register_role_handler(role_name, handler)
        
        # Create a simple task
        task = TaskAssignment(
            assigned_by=DirectorateID.D5_ORCHESTRATION,
            assigned_to=DirectorateID.D4_KNOWLEDGE,
            mission_id="test_mission",
            objective=f"Test {role_name}",
            priority=MessagePriority.NORMAL,
            input_data={"test": "data"}
        )
        
        agent.set_role(role_name)
        result = agent._execute_task(task)
        
        # Verify result structure
        assert result.task_id == task.task_id, "Task ID mismatch"
        assert result.source == DirectorateID.D4_KNOWLEDGE, "Source mismatch"
        assert isinstance(result.output, dict), "Output should be a dict"
        assert isinstance(result.confidence, float), "Confidence should be a float"
        
        print(f"✅ {role_name} handler works")
    
    print("\n✅ D4 Role Templates test PASSED")


def test_d4_end_to_end_director_delegation():
    """Test D4 Director Agent end-to-end task delegation."""
    print("\n" + "="*80)
    print("TEST: D4 Director Agent End-to-End Delegation")
    print("="*80)
    
    director = D4DirectorAgent()
    
    # Register role templates
    for role_name, handler in D4_ROLE_TEMPLATES.items():
        director.register_role_template(role_name, handler)
    
    # Create a task
    task = TaskAssignment(
        assigned_by=DirectorateID.D5_ORCHESTRATION,
        assigned_to=DirectorateID.D4_KNOWLEDGE,
        mission_id="test_e2e_mission",
        objective="Store test data",
        priority=MessagePriority.NORMAL,
        input_data={"test": "data"}
    )
    
    # Handle task through Director Agent
    result = director.handle_task(task)
    
    # Verify result
    assert result.task_id == task.task_id, "Task ID mismatch"
    assert result.source == DirectorateID.D4_KNOWLEDGE, "Source mismatch"
    assert isinstance(result.output, dict), "Output should be a dict"
    
    # Check if workers were created
    assert len(director.workers) > 0, "Director should have created workers"
    print(f"✅ Director created {len(director.workers)} workers")
    
    # Check blackboard has data
    assert len(director.blackboard.list_keys()) > 0, "Blackboard should have data"
    print(f"✅ Blackboard has {len(director.blackboard.list_keys())} entries")
    
    print("\n✅ D4 Director Agent End-to-End test PASSED")


@pytest.mark.skip(reason="Missing required pytest fixtures")
def test_directorates_agent_team(directorate_name, shared_blackboard_class, role_based_worker_class, director_agent_class, role_templates, directorate_id):
    """Generic test function for any directorate's Agent Team components."""
    print("\n" + "="*80)
    print(f"TEST: {directorate_name} Agent Team Architecture")
    print("="*80)
    
    # Test Shared Blackboard
    bb = shared_blackboard_class()
    bb.write("test_key", {"value": 42}, "test_agent")
    result = bb.read("test_key")
    assert result == {"value": 42}, f"{directorate_name} Blackboard write/read failed"
    print(f"✅ {directorate_name} Shared Blackboard works")
    
    # Test Worker Agent
    agent = role_based_worker_class(agent_id="test_worker", blackboard=bb)
    assert agent.agent_id == "test_worker", f"{directorate_name} Agent ID mismatch"
    assert agent.status == "IDLE", f"{directorate_name} Initial status should be IDLE"
    agent.set_role(list(role_templates.keys())[0])
    assert agent.status == "READY", f"{directorate_name} Status should be READY after role assignment"
    print(f"✅ {directorate_name} Worker Agent works")
    
    # Test Director Agent
    director = director_agent_class(agent_id="test_director")
    assert director.agent_id == "test_director", f"{directorate_name} Director ID mismatch"
    for role_name, handler in role_templates.items():
        director.register_role_template(role_name, handler)
    assert len(director._role_templates) == len(role_templates), f"{directorate_name} Role template registration failed"
    print(f"✅ {directorate_name} Director Agent works ({len(role_templates)} roles)")
    
    # Test Role Templates
    for role_name, handler in role_templates.items():
        agent.register_role_handler(role_name, handler)
        task = TaskAssignment(
            assigned_by=DirectorateID.D5_ORCHESTRATION,
            assigned_to=directorate_id,
            mission_id="test_mission",
            objective=f"Test {role_name}",
            priority=MessagePriority.NORMAL,
            input_data={"test": "data"}
        )
        agent.set_role(role_name)
        result = agent._execute_task(task)
        assert result.task_id == task.task_id, f"{directorate_name} {role_name} Task ID mismatch"
        assert result.source == directorate_id, f"{directorate_name} {role_name} Source mismatch"
    print(f"✅ {directorate_name} Role Templates work")
    
    # Test End-to-End Director Delegation
    director = director_agent_class()
    for role_name, handler in role_templates.items():
        director.register_role_template(role_name, handler)
    task = TaskAssignment(
        assigned_by=DirectorateID.D5_ORCHESTRATION,
        assigned_to=directorate_id,
        mission_id="test_e2e_mission",
        objective=f"Test {directorate_name}",
        priority=MessagePriority.NORMAL,
        input_data={"test": "data"}
    )
    result = director.handle_task(task)
    assert result.task_id == task.task_id, f"{directorate_name} E2E Task ID mismatch"
    assert len(director.workers) > 0, f"{directorate_name} Director should have created workers"
    assert len(director.blackboard.list_keys()) > 0, f"{directorate_name} Blackboard should have data"
    print(f"✅ {directorate_name} End-to-End Delegation works")
    
    print(f"\n✅ {directorate_name} Agent Team Architecture test PASSED")


if __name__ == "__main__":
    # Run D3 and D4 specific tests
    test_d3_shared_blackboard()
    test_d3_worker_agent()
    test_d3_director_agent()
    test_d3_role_templates()
    test_d3_end_to_end_director_delegation()
    
    test_d4_shared_blackboard()
    test_d4_worker_agent()
    test_d4_director_agent()
    test_d4_role_templates()
    test_d4_end_to_end_director_delegation()
    
    # Run generic tests for remaining directorates
    test_directorates_agent_team(
        "D5 Orchestration",
        D5SharedBlackboard,
        D5RoleBasedWorker,
        D5DirectorAgent,
        D5_ROLE_TEMPLATES,
        DirectorateID.D5_ORCHESTRATION
    )
    
    test_directorates_agent_team(
        "D7 Communication",
        D7SharedBlackboard,
        D7RoleBasedWorker,
        D7DirectorAgent,
        D7_ROLE_TEMPLATES,
        DirectorateID.D7_COMMUNICATION
    )
    
    test_directorates_agent_team(
        "D8 Dissemination",
        D8SharedBlackboard,
        D8RoleBasedWorker,
        D8DirectorAgent,
        D8_ROLE_TEMPLATES,
        DirectorateID.D8_DISSEMINATION
    )
    
    test_directorates_agent_team(
        "D9 Counterintel",
        D9SharedBlackboard,
        D9RoleBasedWorker,
        D9DirectorAgent,
        D9_ROLE_TEMPLATES,
        DirectorateID.D9_COUNTERINTEL
    )
    
    test_directorates_agent_team(
        "D11 Command",
        D11SharedBlackboard,
        D11RoleBasedWorker,
        D11DirectorAgent,
        D11_ROLE_TEMPLATES,
        DirectorateID.D11_COMMAND
    )
    
    test_directorates_agent_team(
        "D12 HITL",
        D12SharedBlackboard,
        D12RoleBasedWorker,
        D12DirectorAgent,
        D12_ROLE_TEMPLATES,
        DirectorateID.D12_HITL
    )
    
    test_directorates_agent_team(
        "D13 RDE",
        D13SharedBlackboard,
        D13RoleBasedWorker,
        D13DirectorAgent,
        D13_ROLE_TEMPLATES,
        DirectorateID.D13_RDE
    )
    
    print("\n" + "="*80)
    print("ALL AGENT TEAM ARCHITECTURE TESTS PASSED")
    print("Directorates tested: D3, D4, D5, D7, D8, D9, D11, D12, D13")
    print("="*80)
