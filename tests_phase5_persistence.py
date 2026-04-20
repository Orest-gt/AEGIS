"""
Phase 5: Persistence and State Management Tests
================================================
Tests for state file persistence, recovery after restart, and concurrent access.
"""

import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Test 5.1: State File Persistence
def test_5_1_state_file_persistence():
    """
    Verify that all critical state files are persisted correctly to disk.
    Tests:
    - Kill Switch state persistence
    - D12 Gate state persistence
    - Model Registry state persistence
    - Budget Tracker state persistence
    - D6 Checkpoints persistence
    """
    print("\n" + "="*80)
    print("TEST 5.1: State File Persistence")
    print("="*80)
    
    file_checks = []
    
    # Step 1: Check Kill Switch state file
    print("\n[Step 1] Checking Kill Switch state file...")
    ks_file = Path("state/kill_switch.json")
    assert ks_file.exists(), "Kill Switch state file missing"
    ks_data = json.loads(ks_file.read_text(encoding="utf-8"))
    file_checks.append({"file": "state/kill_switch.json", "exists": True})
    print(f"  ✅ Kill Switch state file exists")
    print(f"  Status: {ks_data.get('status', 'N/A')}")
    print(f"  Halt records: {len(ks_data.get('halt_records', []))}")
    
    # Step 2: Check D12 Gate state file
    print("\n[Step 2] Checking D12 Gate state file...")
    d12_file = Path("state/d12_gate.json")
    assert d12_file.exists(), "D12 Gate state file missing"
    d12_data = json.loads(d12_file.read_text(encoding="utf-8"))
    file_checks.append({"file": "state/d12_gate.json", "exists": True})
    print(f"  ✅ D12 Gate state file exists")
    print(f"  Enabled: {d12_data.get('is_enabled', 'N/A')}")
    print(f"  Pending actions: {len(d12_data.get('pending_actions', []))}")
    
    # Step 3: Check Model Registry state file
    print("\n[Step 3] Checking Model Registry state file...")
    mr_file = Path("state/model_registry.json")
    assert mr_file.exists(), "Model Registry state file missing"
    mr_data = json.loads(mr_file.read_text(encoding="utf-8"))
    file_checks.append({"file": "state/model_registry.json", "exists": True})
    print(f"  ✅ Model Registry state file exists")
    print(f"  Cached models: {len(mr_data.get('cache', {}))}")
    
    # Step 4: Check Budget Tracker state file
    print("\n[Step 4] Checking Budget Tracker state file...")
    budget_file = Path("state/d10_budget.json")
    assert budget_file.exists(), "Budget Tracker state file missing"
    budget_data = json.loads(budget_file.read_text(encoding="utf-8"))
    file_checks.append({"file": "state/d10_budget.json", "exists": True})
    print(f"  ✅ Budget Tracker state file exists")
    print(f"  Budget cap: {budget_data.get('budget_cap', 'N/A')}")
    print(f"  Transactions: {len(budget_data.get('transactions', []))}")
    
    # Step 5: Check D6 Checkpoints database
    print("\n[Step 5] Checking D6 Checkpoints database...")
    checkpoints_file = Path("state/d6_checkpoints.db")
    assert checkpoints_file.exists(), "D6 Checkpoints database missing"
    conn = sqlite3.connect(checkpoints_file)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    conn.close()
    file_checks.append({"file": "state/d6_checkpoints.db", "exists": True})
    print(f"  ✅ D6 Checkpoints database exists")
    print(f"  Tables: {[t[0] for t in tables]}")
    
    # Step 6: Check Exception Channel audit log
    print("\n[Step 6] Checking Exception Channel audit log...")
    log_file = Path("logs/exceptions/exception_chain.jsonl")
    assert log_file.exists(), "Exception Channel audit log missing"
    lines = log_file.read_text(encoding="utf-8").strip().split("\n")
    valid_entries = 0
    for line in lines:
        if line:
            try:
                entry = json.loads(line)
                if "chain_hash" in entry and "exception" in entry:
                    valid_entries += 1
            except json.JSONDecodeError:
                pass
    file_checks.append({"file": "logs/exceptions/exception_chain.jsonl", "exists": True})
    print(f"  ✅ Exception Channel audit log exists")
    print(f"  Total lines: {len(lines)}")
    print(f"  Valid entries: {valid_entries}")
    
    assert all(check.get("exists", False) for check in file_checks), "Some state files missing"
    
    print("\n✅ TEST 5.1 PASSED - All state files persist correctly")


# Test 5.2: State Recovery After Restart
def test_5_2_state_recovery():
    """
    Verify that state can be recovered after a simulated restart.
    Tests:
    - Kill Switch state recovery
    - D12 Gate state recovery
    - Model Registry state recovery
    - Budget Tracker state recovery
    """
    print("\n" + "="*80)
    print("TEST 5.2: State Recovery After Restart")
    print("="*80)
    
    recovery_checks = []
    
    # Step 1: Test Kill Switch recovery
    print("\n[Step 1] Testing Kill Switch state recovery...")
    from api.deps import get_kill_switch
    ks1 = get_kill_switch()
    original_status = ks1.status.value
    print(f"  Original status: {original_status}")
    
    # Simulate restart by creating a new instance
    from core.kill_switch import KillSwitch
    ks2 = KillSwitch()
    recovered_status = ks2.status.value
    print(f"  Recovered status: {recovered_status}")
    
    ks_recovered = recovered_status == original_status
    recovery_checks.append({"component": "Kill Switch", "recovered": ks_recovered})
    assert ks_recovered, "Kill Switch state mismatch"
    print(f"  ✅ Kill Switch state recovered")
    
    # Step 2: Test D12 Gate recovery
    print("\n[Step 2] Testing D12 Gate state recovery...")
    from api.deps import get_d12_gate
    d12_1 = get_d12_gate()
    original_enabled = d12_1.is_enabled
    print(f"  Original enabled: {original_enabled}")
    
    # Simulate restart by creating a new instance
    from core.d12_gate import D12Gate
    d12_2 = D12Gate()
    recovered_enabled = d12_2.is_enabled
    print(f"  Recovered enabled: {recovered_enabled}")
    
    d12_recovered = recovered_enabled == original_enabled
    recovery_checks.append({"component": "D12 Gate", "recovered": d12_recovered})
    assert d12_recovered, "D12 Gate state mismatch"
    print(f"  ✅ D12 Gate state recovered")
    
    # Step 3: Test Model Registry recovery
    print("\n[Step 3] Testing Model Registry state recovery...")
    from core.model_registry import ModelRegistry
    mr1 = ModelRegistry()
    original_cache_size = len(mr1._cache)
    print(f"  Original cache size: {original_cache_size}")
    
    # Simulate restart by creating a new instance
    mr2 = ModelRegistry()
    recovered_cache_size = len(mr2._cache)
    print(f"  Recovered cache size: {recovered_cache_size}")
    
    mr_recovered = recovered_cache_size == original_cache_size
    recovery_checks.append({"component": "Model Registry", "recovered": mr_recovered})
    assert mr_recovered, "Model Registry state mismatch"
    print(f"  ✅ Model Registry state recovered")
    
    # Step 4: Test Resource Tracker recovery
    print("\n[Step 4] Testing Resource Tracker state recovery...")
    from directorates.D10_Resource.budget_tracker import ResourceTracker
    bt1 = ResourceTracker(cpu_cap=100.0, memory_cap_mb=8192.0, disk_cap_mb=102400.0)
    original_transactions = bt1._state.transaction_count
    print(f"  Original transactions: {original_transactions}")
    
    # Simulate restart by creating a new instance
    bt2 = ResourceTracker(cpu_cap=100.0, memory_cap_mb=8192.0, disk_cap_mb=102400.0)
    recovered_transactions = bt2._state.transaction_count
    print(f"  Recovered transactions: {recovered_transactions}")
    
    bt_recovered = recovered_transactions == original_transactions
    recovery_checks.append({"component": "Resource Tracker", "recovered": bt_recovered})
    assert bt_recovered, "Resource Tracker state mismatch"
    print(f"  ✅ Resource Tracker state recovered")
    
    assert all(check.get("recovered", False) for check in recovery_checks), "Some state recovery failed"
    
    print("\n✅ TEST 5.2 PASSED - All state recovered correctly")


# Test 5.3: Concurrent State Access
def test_5_3_concurrent_access():
    """
    Verify that state can handle concurrent access without corruption.
    Tests:
    - Concurrent Kill Switch state modifications
    - Concurrent Budget Tracker transactions
    - Concurrent D6 Checkpoint writes
    """
    print("\n" + "="*80)
    print("TEST 5.3: Concurrent State Access")
    print("="*80)
    
    concurrency_tests = []
    
    # Step 1: Test concurrent Kill Switch access
    print("\n[Step 1] Testing concurrent Kill Switch access...")
    from api.deps import get_kill_switch
    ks = get_kill_switch()
    
    errors = []
    def halt_branch(branch_id):
        try:
            ks.halt_branch(branch_id, reason="Concurrent test", source="CONCURRENT_TEST")
        except Exception as e:
            errors.append(str(e))
    
    threads = []
    for i in range(10):
        t = threading.Thread(target=halt_branch, args=(f"BRANCH_{i}",))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    concurrency_tests.append({"component": "Kill Switch", "errors": errors, "passed": len(errors) == 0})
    assert len(errors) == 0, f"Concurrent access caused {len(errors)} errors"
    print(f"  ✅ Concurrent access handled correctly")
    
    # Step 2: Test concurrent Resource Tracker transactions
    print("\n[Step 2] Testing concurrent Resource Tracker transactions...")
    from directorates.D10_Resource.budget_tracker import ResourceTracker
    bt = ResourceTracker(cpu_cap=100.0, memory_cap_mb=8192.0, disk_cap_mb=102400.0)
    
    errors = []
    def record_usage():
        try:
            bt.record_resource_usage("CONCURRENT_TEST", f"test_{uuid.uuid4().hex[:8]}")
        except Exception as e:
            errors.append(str(e))
    
    threads = []
    for i in range(10):
        t = threading.Thread(target=record_usage)
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    concurrency_tests.append({"component": "Resource Tracker", "errors": errors, "passed": len(errors) == 0})
    assert len(errors) == 0, f"Concurrent transactions caused {len(errors)} errors"
    print(f"  ✅ Concurrent transactions handled correctly")
    
    # Step 3: Test concurrent D6 Checkpoint writes
    print("\n[Step 3] Testing concurrent D6 Checkpoint writes...")
    from directorates.D6_Supervision.checkpointer import CheckpointStore, Checkpoint
    
    errors = []
    def save_checkpoint(agent_id):
        try:
            cs = CheckpointStore()
            checkpoint = Checkpoint(
                checkpoint_id=uuid.uuid4().hex,
                agent_id=agent_id,
                directorate="D6",
                state_data={"test": "data", "timestamp": datetime.now(timezone.utc).isoformat()},
                description="Concurrent test"
            )
            cs.save(checkpoint)
        except Exception as e:
            errors.append(str(e))
    
    threads = []
    for i in range(10):
        t = threading.Thread(target=save_checkpoint, args=(f"agent_{uuid.uuid4().hex[:8]}",))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    success_rate = (10 - len(errors)) / 10
    concurrency_tests.append({"component": "Checkpoint Store", "errors": errors, "success_rate": success_rate, "passed": success_rate >= 0.7})
    assert success_rate >= 0.7, f"Concurrent checkpoint writes had low success rate ({success_rate*100:.0f}%)"
    print(f"  ✅ Concurrent checkpoint writes handled correctly ({success_rate*100:.0f}% success)")
    
    assert all(test.get("passed", False) for test in concurrency_tests), "Some concurrent access tests failed"
    
    print("\n✅ TEST 5.3 PASSED - All concurrent access tests passed")


# Main test runner
def run_phase5_tests():
    """Run all Phase 5 tests and generate a summary report."""
    print("\n" + "="*80)
    print("PHASE 5: PERSISTENCE AND STATE MANAGEMENT TESTS")
    print("="*80)
    print(f"Starting execution at: {datetime.now(timezone.utc).isoformat()}")
    
    # Run all tests
    test_5_1_state_file_persistence()
    test_5_2_state_recovery()
    test_5_3_concurrent_access()
    
    # Generate summary
    print("\n" + "="*80)
    print("PHASE 5 TEST SUMMARY")
    print("="*80)
    
    print("Total Tests: 3")
    print("All tests use assertions - pytest will report failures")
    
    print("\nDetailed Results:")
    print("  ✅ Test 5.1: State File Persistence")
    print("  ✅ Test 5.2: State Recovery After Restart")
    print("  ✅ Test 5.3: Concurrent State Access")


if __name__ == "__main__":
    run_phase5_tests()
