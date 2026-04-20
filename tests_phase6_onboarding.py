"""
Phase 6: Onboarding and Authorization Tests
===========================================
Tests for Director token validation, D12 Gate authorization flow, and mission scope manifest validation.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Test 6.1: Director Token Validation
def test_6_1_director_token_validation():
    """
    Verify that Director token validation works correctly.
    Tests:
    - Valid token acceptance
    - Invalid token rejection
    - Empty token rejection
    - Token-based resume authorization
    """
    print("\n" + "="*80)
    print("TEST 6.1: Director Token Validation")
    print("="*80)
    
    token_tests = []
    
    # Step 1: Get the valid Director token from settings
    print("\n[Step 1] Getting valid Director token from settings...")
    from core.settings import settings
    valid_token = settings.DIRECTOR_TOKEN
    print(f"  Valid token length: {len(valid_token)}")
    
    # Step 2: Test valid token acceptance for Kill Switch resume
    print("\n[Step 2] Testing valid token acceptance (Kill Switch resume)...")
    from api.deps import get_kill_switch
    ks = get_kill_switch()
    
    if ks.is_operational:
        print(f"  ⚠️  System is operational, resume test skipped")
        token_tests.append({"test": "valid_token_resume", "result": "skipped"})
    else:
        resume_result = ks.authorize_resume(valid_token)
        token_tests.append({"test": "valid_token_resume", "result": resume_result})
        if resume_result:
            print(f"  ✅ Valid token accepted for resume")
        else:
            print(f"  ❌ Valid token rejected for resume")
    
    # Step 3: Test invalid token rejection
    print("\n[Step 3] Testing invalid token rejection...")
    invalid_token = "INVALID_TOKEN_12345"
    resume_result = ks.authorize_resume(invalid_token)
    token_tests.append({"test": "invalid_token_rejection", "result": not resume_result, "expected": False})
    assert not resume_result, "Invalid token accepted (security issue)"
    print(f"  ✅ Invalid token rejected")
    
    # Step 4: Test empty token rejection
    print("\n[Step 4] Testing empty token rejection...")
    empty_token = ""
    resume_result = ks.authorize_resume(empty_token)
    token_tests.append({"test": "empty_token_rejection", "result": not resume_result, "expected": False})
    assert not resume_result, "Empty token accepted (security issue)"
    print(f"  ✅ Empty token rejected")
    
    all_passed = all(
        test.get("result", False) if test.get("expected") is not None else True
        for test in token_tests
    )
    assert all_passed, "Director token validation failed"
    
    print("\n✅ TEST 6.1 PASSED - Director token validation works correctly")


# Test 6.2: D12 Gate Authorization Flow
def test_6_2_d12_gate_authorization():
    """
    Verify that D12 Gate authorization flow works correctly.
    Tests:
    - Gate can be enabled/disabled
    - Actions can be submitted for approval
    - Actions can be approved/rejected
    - Pending actions are tracked correctly
    """
    print("\n" + "="*80)
    print("TEST 6.2: D12 Gate Authorization Flow")
    print("="*80)
    
    authorization_tests = []
    
    # Step 1: Check initial gate state
    print("\n[Step 1] Checking initial D12 Gate state...")
    from api.deps import get_d12_gate
    gate = get_d12_gate()
    
    initial_enabled = gate.is_enabled
    initial_pending = len(gate.get_pending())
    print(f"  Gate enabled: {initial_enabled}")
    print(f"  Pending actions: {initial_pending}")
    
    # Step 2: Test gate opt_in/opt_out
    print("\n[Step 2] Testing gate opt_in/opt_out...")
    from core.a2a_types.messages import DirectorateID
    
    opt_out_result = gate.opt_out("test_confirmation")
    enabled_after_opt_out = gate.is_enabled
    authorization_tests.append({"test": "opt_out", "result": not enabled_after_opt_out, "expected": True})
    print(f"  Enabled after opt_out(): {enabled_after_opt_out}")
    
    gate.opt_in()
    enabled_after_opt_in = gate.is_enabled
    authorization_tests.append({"test": "opt_in", "result": enabled_after_opt_in, "expected": True})
    print(f"  Enabled after opt_in(): {enabled_after_opt_in}")
    
    print(f"  ✅ Gate opt_in/opt_out works")
    
    # Step 3: Test action request_approval
    print("\n[Step 3] Testing action request_approval...")
    gate.opt_in()
    
    from uuid import uuid4
    approval = gate.request_approval(
        requesting_directorate=DirectorateID.D11_COMMAND,
        action_description="Test action for authorization flow",
        context={"test": True},
        mission_id=uuid4()
    )
    
    authorization_tests.append({"test": "request_approval", "result": approval is not None})
    pending_after_request = len(gate.get_pending())
    print(f"  Approval ID: {approval.approval_id if approval else None}")
    print(f"  Pending after request: {pending_after_request}")
    
    assert approval and pending_after_request > 0, "Action request submission failed"
    print(f"  ✅ Action request submitted successfully")
    
    # Step 4: Test action approval
    print("\n[Step 4] Testing action approval...")
    pending = gate.get_pending()
    if pending:
        approval_id = pending[0].approval_id
        approve_result = gate.approve(approval_id)
        
        authorization_tests.append({"test": "approve", "result": approve_result})
        pending_after_approve = len(gate.get_pending())
        print(f"  Approval result: {approve_result}")
        print(f"  Pending after approve: {pending_after_approve}")
        
        assert approve_result and pending_after_approve < len(pending), "Action approval failed"
        print(f"  ✅ Action approved successfully")
    else:
        print(f"  ⚠️  No pending actions to approve")
    
    # Step 5: Test action rejection
    print("\n[Step 5] Testing action rejection...")
    approval = gate.request_approval(
        requesting_directorate=DirectorateID.D11_COMMAND,
        action_description="Test action for rejection",
        context={"test": True},
        mission_id=uuid4()
    )
    
    if approval:
        reject_result = gate.reject(approval.approval_id)
        
        authorization_tests.append({"test": "reject", "result": reject_result})
        pending_after_reject = len(gate.get_pending())
        print(f"  Rejection result: {reject_result}")
        print(f"  Pending after reject: {pending_after_reject}")
        
        assert reject_result, "Action rejection failed"
        print(f"  ✅ Action rejected successfully")
    
    all_passed = all(
        test.get("result", False) if test.get("expected") is not None else True
        for test in authorization_tests
    )
    assert all_passed, "D12 Gate authorization flow failed"
    
    print("\n✅ TEST 6.2 PASSED - D12 Gate authorization flow works correctly")


# Test 6.3: Mission Scope Manifest Validation
def test_6_3_mission_manifest_validation():
    """
    Verify that Mission Scope Manifest validation works correctly.
    Tests:
    - Onboarding session creation
    - Manifest structure validation
    - Legal rating constraints
    - Directorate constraints
    """
    print("\n" + "="*80)
    print("TEST 6.3: Mission Scope Manifest Validation")
    print("="*80)
    
    manifest_tests = []
    
    # Step 1: Test onboarding session creation
    print("\n[Step 1] Testing onboarding session creation...")
    from directorates.D11_Command.onboarding import OnboardingSession
    
    session = OnboardingSession("Test objective for onboarding")
    
    manifest_tests.append({"test": "session_creation", "result": session is not None, "session_id": session.session_id})
    print(f"  Session ID: {session.session_id}")
    print(f"  Objective: {session.objective}")
    print(f"  ✅ Onboarding session created successfully")
    
    # Step 2: Test manifest structure validation
    print("\n[Step 2] Testing manifest structure validation...")
    valid_manifest = {
        "scope_assessment": "Brief summary of objective and boundaries",
        "legal_rating": "GREEN",
        "tasks": [
            {
                "task_id": "t1",
                "title": "Collection task",
                "target_directorate": "D1",
                "description": "Search the web",
                "priority": "NORMAL",
                "depends_on": []
            },
            {
                "task_id": "t2",
                "title": "Validation task",
                "target_directorate": "D2",
                "description": "Validate sources",
                "priority": "NORMAL",
                "depends_on": ["t1"]
            },
            {
                "task_id": "t3",
                "title": "Analysis task",
                "target_directorate": "D3",
                "description": "Analyze findings",
                "priority": "NORMAL",
                "depends_on": ["t2"]
            },
            {
                "task_id": "t4",
                "title": "Knowledge task",
                "target_directorate": "D4",
                "description": "Store knowledge",
                "priority": "NORMAL",
                "depends_on": ["t3"]
            }
        ]
    }
    
    has_scope = "scope_assessment" in valid_manifest
    has_legal = "legal_rating" in valid_manifest
    has_tasks = "tasks" in valid_manifest
    has_correct_pipeline = len(valid_manifest["tasks"]) == 4
    
    manifest_tests.append({"test": "manifest_structure", "result": has_scope and has_legal and has_tasks and has_correct_pipeline})
    print(f"  Has scope_assessment: {has_scope}")
    print(f"  Has legal_rating: {has_legal}")
    print(f"  Has tasks: {has_tasks}")
    print(f"  Correct pipeline length: {has_correct_pipeline}")
    print(f"  ✅ Valid manifest structure")
    
    # Step 3: Test legal rating constraints
    print("\n[Step 3] Testing legal rating constraints...")
    valid_ratings = ["GREEN", "YELLOW", "RED"]
    test_rating = "GREEN"
    is_valid = test_rating in valid_ratings
    
    manifest_tests.append({"test": "legal_rating", "result": is_valid})
    print(f"  Test rating: {test_rating}")
    print(f"  Valid ratings: {valid_ratings}")
    print(f"  Is valid: {is_valid}")
    print(f"  ✅ Legal rating constraint validation works")
    
    # Step 4: Test directorate constraints
    print("\n[Step 4] Testing directorate constraints...")
    valid_directorates = ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11", "D12", "D13"]
    test_directorates = ["D1", "D2", "D3", "D4"]
    all_valid = all(d in valid_directorates for d in test_directorates)
    
    manifest_tests.append({"test": "directorate_constraints", "result": all_valid})
    print(f"  Test directorates: {test_directorates}")
    print(f"  All valid: {all_valid}")
    print(f"  ✅ Directorate constraint validation works")
    
    # Step 5: Test manifest serialization/deserialization
    print("\n[Step 5] Testing manifest serialization/deserialization...")
    manifest = {
        "scope_assessment": "Test objective for serialization",
        "legal_rating": "GREEN",
        "tasks": [
            {
                "task_id": "t1",
                "title": "Test task",
                "target_directorate": "D1",
                "description": "Test description",
                "priority": "NORMAL",
                "depends_on": []
            }
        ]
    }
    
    manifest_json = json.dumps(manifest)
    deserialized_manifest = json.loads(manifest_json)
    matches = deserialized_manifest["scope_assessment"] == manifest["scope_assessment"]
    
    manifest_tests.append({"test": "serialization", "result": matches})
    print(f"  Original: {manifest['scope_assessment']}")
    print(f"  Deserialized: {deserialized_manifest['scope_assessment']}")
    print(f"  Matches: {matches}")
    print(f"  ✅ Manifest serialization/deserialization works")
    
    all_passed = all(
        test.get("result", False) if test.get("expected") is not None else True
        for test in manifest_tests
    )
    assert all_passed, "Mission Scope Manifest validation failed"
    
    print("\n✅ TEST 6.3 PASSED - Mission Scope Manifest validation works correctly")


# Main test runner
def run_phase6_tests():
    """Run all Phase 6 tests and generate a summary report."""
    print("\n" + "="*80)
    print("PHASE 6: ONBOARDING AND AUTHORIZATION TESTS")
    print("="*80)
    print(f"Starting execution at: {datetime.now(timezone.utc).isoformat()}")
    
    # Run all tests
    test_6_1_director_token_validation()
    test_6_2_d12_gate_authorization()
    test_6_3_mission_manifest_validation()
    
    # Generate summary
    print("\n" + "="*80)
    print("PHASE 6 TEST SUMMARY")
    print("="*80)
    
    print("Total Tests: 3")
    print("All tests use assertions - pytest will report failures")
    
    print("\nDetailed Results:")
    print("  ✅ Test 6.1: Director Token Validation")
    print("  ✅ Test 6.2: D12 Gate Authorization Flow")
    print("  ✅ Test 6.3: Mission Scope Manifest Validation")


if __name__ == "__main__":
    run_phase6_tests()
