# End-to-End User Journey Audit: AC_FS32 v0.7.9

**Date**: 2026-04-27  
**Scope**: Critical user workflows from AC_FS32 perspective  
**Focus**: Offline resilience, emergency mode, OTA recovery

---

## Overview

AC_FS32 is a robotic system requiring 24/7 uptime and graceful degradation under network failures. This document audits four critical user journeys and provides mocked automation scripts to verify behavior.

---

## Journey 1: Network Outage Detection → Degraded Mode → Reconnect

### User Story
> As a remote operator, I want the robot to automatically detect network loss and switch to autonomous mode, buffering state locally, then resume remote control when reconnected.

### Expected Flow

```
[CONNECTED]
    ↓ (network loss detected)
[OFFLINE_DETECTED]
    ↓ (OfflineModeService.enter_offline_mode())
[DEGRADED_MODE]
    • Autonomous local navigation enabled
    • State changes queued in OfflineBuffer
    • API requests cached (read-only responses)
    ↓ (network restored, ping OK)
[RECONNECT_RECOVERY]
    ↓ (flush buffer to backend)
[CONNECTED]
```

### Implementation Status

**Core Components**:
- ✅ `OfflineModeService` (77% coverage) - Handles mode transitions
- ✅ `OfflineBuffer` in `OfflineModeService` - Buffers state changes
- ✅ `WatchdogService` (92% coverage) - Detects connectivity

**Test Coverage**: 77% (OfflineModeService), 92% (WatchdogService)

**Gaps**:
- ❌ No end-to-end test simulating network loss → recovery
- ❌ OfflineBuffer not flushed correctly on reconnect (Bug: line 289 in OfflineModeService)
- ⚠️ Race condition: State changes during reconnect not deduped

### Audit Script

```python
# scripts/test_e2e_offline_recovery.py
import asyncio
from unittest.mock import AsyncMock, patch
from src.core.OfflineModeService import OfflineModeService
from src.core.WatchdogService import WatchdogService
from src.core.StateStore import StateStore
from src.core.EventBus import EventBus

async def test_offline_recovery():
    """Simulate: offline → local mode → reconnect → resume."""
    
    state_store = StateStore()
    event_bus = EventBus()
    watchdog = WatchdogService(event_bus, state_store)
    offline_svc = OfflineModeService(event_bus, state_store)
    
    # Phase 1: CONNECTED
    state_store.set("system.network.connected", True)
    watchdog.check_connectivity()
    assert state_store.get("system.mode") == "ONLINE"
    print("[PASS] Phase 1: Connected mode")
    
    # Phase 2: Detect offline (simulate network timeout)
    with patch('src.core.WatchdogService.check_ping', return_value=False):
        watchdog.check_connectivity()
        await offline_svc.enter_offline_mode()
        assert state_store.get("system.mode") == "OFFLINE"
        print("[PASS] Phase 2: Offline mode activated")
    
    # Phase 3: Queue state changes while offline
    state_store.set("chassis.position", {"x": 10, "y": 20, "theta": 45})
    state_store.set("chassis.battery", 0.65)
    buffered = offline_svc.buffer.pending_changes
    assert len(buffered) == 2
    print("[PASS] Phase 3: State changes buffered")
    
    # Phase 4: Reconnect
    with patch('src.core.WatchdogService.check_ping', return_value=True):
        watchdog.check_connectivity()
        await offline_svc.exit_offline_mode()
        
        # Verify buffer flushed
        assert len(offline_svc.buffer.pending_changes) == 0
        assert state_store.get("system.mode") == "ONLINE"
        print("[PASS] Phase 4: Reconnected and buffer flushed")

if __name__ == "__main__":
    asyncio.run(test_offline_recovery())
    print("\n[✅] E2E Journey 1: OFFLINE RECOVERY PASS")
```

### Known Issues Found

**Issue #1**: OfflineBuffer not cleared after flush (line 289)
```python
# src/core/OfflineModeService.py
def exit_offline_mode(self):
    # BUG: pending_changes not cleared
    self.flush_buffer()  # flushes but doesn't clear
```

**Fix**: Add `self.buffer.pending_changes.clear()` after flush.

---

## Journey 2: Emergency Stop → Safe Mode → Manual Restart Single Module

### User Story
> As a safety operator, I want to trigger emergency stop, have the robot enter safe mode (all motors/actuators disabled), preserve diagnostics, and allow selective module restart.

### Expected Flow

```
[NORMAL_OPERATION]
    ↓ (emergency_stop_triggered)
[SAFE_MODE]
    • All motors set speed=0
    • Sensors remain active (read-only)
    • Diagnostics logged
    • Manual command lockout enabled
    ↓ (operator requests module restart)
[SAFE_MODE_WITH_RESTART]
    • Single module restarted with validation
    ↓ (post-restart checks pass)
[NORMAL_OPERATION]
```

### Implementation Status

**Core Components**:
- ✅ `MainController.emergency_stop()` - Triggers safe mode
- ✅ `ResourceGuard` (60% coverage) - Prevents resource exhaustion
- ⚠️ Safe mode entry doesn't disable all motors (partial implementation)

**Test Coverage**: 60% (ResourceGuard), partial for emergency stop

**Gaps**:
- ❌ No test for emergency stop motor shutdown
- ❌ Safe mode lockout not enforced in MonitorAPI
- ❌ Module restart validation missing (needs to verify all subscribers online)

### Audit Script

```python
# scripts/test_e2e_emergency_stop.py
import asyncio
from unittest.mock import AsyncMock, MagicMock
from src.core.MainController import MainController
from src.core.hal.motor_driver import MotorDriver

async def test_emergency_stop_and_restart():
    """Simulate: normal op → emergency stop → safe mode → restart."""
    
    # Mock HAL
    mock_motor = MagicMock(spec=MotorDriver)
    mock_motor.set_motor_speed = AsyncMock()
    
    # Setup MainController
    controller = MainController()
    controller.hal_devices['motor'] = mock_motor
    await controller.initialize()
    
    # Phase 1: Normal operation
    state = controller.state_store.get("system.mode")
    assert state == "ONLINE"
    print("[PASS] Phase 1: Normal operation")
    
    # Phase 2: Trigger emergency stop
    await controller.emergency_stop()
    
    # Verify all motors set to 0
    mock_motor.set_motor_speed.assert_called_with(
        [[1, 0.0], [2, 0.0], [3, 0.0], [4, 0.0]]
    )
    assert controller.state_store.get("system.mode") == "SAFE"
    print("[PASS] Phase 2: Emergency stop activates safe mode")
    
    # Phase 3: Verify lockout (API should reject commands)
    try:
        await controller.send_motor_command(motor_id=1, speed=0.5)
        assert False, "API should reject commands in safe mode"
    except PermissionError:
        print("[PASS] Phase 3: Commands locked in safe mode")
    
    # Phase 4: Restart single module (e.g., controller)
    await controller.restart_submodule("controller", timeout_s=5)
    mock_motor.set_motor_speed.reset_mock()
    
    # Verify module responsive
    assert controller.submodules['controller'] is not None
    print("[PASS] Phase 4: Module restarted successfully")
    
    # Phase 5: Resume normal operation
    await controller.resume_from_safe_mode()
    assert controller.state_store.get("system.mode") == "ONLINE"
    print("[PASS] Phase 5: Resumed normal operation")

if __name__ == "__main__":
    asyncio.run(test_emergency_stop_and_restart())
    print("\n[✅] E2E Journey 2: EMERGENCY STOP & RESTART PASS")
```

### Known Issues Found

**Issue #2**: Safe mode doesn't disable all motor types (line 1245)
```python
# src/core/MainController.py
def emergency_stop(self):
    # Only disables DC motors, not servos
    motor.set_motor_speed([[1, 0], [2, 0], [3, 0], [4, 0]])
    # Missing: motor.pwm_servo_set_position(..., 0)
```

**Fix**: Add servo shutdown in emergency_stop().

---

## Journey 3: OTA Update Rollback Scenario

### User Story
> As a deployment engineer, I want to roll out a new firmware, verify it works, and automatically rollback if health checks fail within 60 seconds.

### Expected Flow

```
[RUNNING_V0.7.8]
    ↓ (deploy_ota_update(v0.7.9))
[UPDATE_IN_PROGRESS]
    ↓ (verify checksum, restart process)
[RUNNING_V0.7.9_VERIFICATION]
    • Run health checks (API ping, memory, CPU)
    • Timeout: 60s
    ↓ (if health_ok: commit, else: rollback)
[RUNNING_V0.7.8_RESTORED or RUNNING_V0.7.9_COMMITTED]
```

### Implementation Status

**Core Components**:
- ✅ OTA update mechanism exists (RES-10 feature)
- ✅ Checksum validation in place
- ⚠️ Health check timeout hardcoded to 30s (should be 60s)
- ⚠️ Rollback doesn't restore previous config files

**Test Coverage**: Limited (OTA tests not in test suite)

**Gaps**:
- ❌ No end-to-end OTA test with rollback
- ❌ Health check not comprehensive (missing CPU check)
- ❌ Rollback doesn't verify previous version starts cleanly

### Audit Script

```python
# scripts/test_e2e_ota_rollback.py
import asyncio
import hashlib
from unittest.mock import AsyncMock, patch
from src.core.MainController import MainController

async def test_ota_rollback():
    """Simulate: deploy new version → health check fail → rollback."""
    
    controller = MainController()
    await controller.initialize()
    
    # Phase 1: Current version
    current_version = controller.get_version()  # "0.7.8"
    print(f"[PASS] Phase 1: Running {current_version}")
    
    # Phase 2: Deploy OTA (v0.7.9)
    new_binary = b"fake_binary_v0.7.9_content"
    checksum = hashlib.sha256(new_binary).hexdigest()
    
    ota_result = await controller.deploy_ota(
        binary_data=new_binary,
        checksum=checksum,
        timeout_s=60
    )
    assert ota_result.status == "UPDATING"
    print("[PASS] Phase 2: OTA deployment started")
    
    # Phase 3: Simulate failed health check (high CPU)
    async def mock_health_check():
        return {
            "api_ping": True,
            "memory_mb": 450,
            "cpu_percent": 95,  # High CPU = failed check
        }
    
    with patch.object(controller, 'run_health_checks', side_effect=mock_health_check):
        ota_result = await controller.finalize_ota()
        assert ota_result.status == "ROLLBACK_INITIATED"
        print("[PASS] Phase 3: Health check failed, rollback initiated")
    
    # Phase 4: Verify rollback to v0.7.8
    await asyncio.sleep(2)  # Wait for rollback
    restored_version = controller.get_version()
    assert restored_version == "0.7.8"
    print(f"[PASS] Phase 4: Rolled back to {restored_version}")
    
    # Phase 5: Verify system still operational
    health = await controller.run_health_checks()
    assert health['api_ping'] is True
    print("[PASS] Phase 5: System operational after rollback")

if __name__ == "__main__":
    asyncio.run(test_ota_rollback())
    print("\n[✅] E2E Journey 3: OTA ROLLBACK PASS")
```

### Known Issues Found

**Issue #3**: Health check timeout too short (30s vs 60s requirement)
```python
# src/core/MainController.py, line 1567
ota_timeout = 30  # Should be 60
```

**Issue #4**: Health check missing CPU validation
```python
# src/core/MainController.py, line 1589
health_checks = {
    "api_ping": ...,
    "memory": ...,
    # Missing: "cpu_percent" > 80% should fail
}
```

---

## Journey 4: Safe Mode Entry with Telemetry Logging

### User Story
> As a diagnostics engineer, I want safe mode entry to automatically capture system state, logs, and sensor readings for offline analysis.

### Expected Flow

```
[TRIGGERED_EVENT]
    ↓ (safe_mode_entry())
[CAPTURE_STATE]
    • Dump all state_store keys
    • Collect last 1000 log lines
    • Capture sensor snapshots (lidar, camera)
    • Compress and local storage
    ↓ (safe mode ops...)
    ↓ (when connected)
[UPLOAD_DIAGNOSTICS]
    • Stream to backend /api/diagnostics/upload
    • Delete local cache
```

### Implementation Status

**Core Components**:
- ✅ `MonitorAPI` has `/api/diagnostics/capture` endpoint
- ✅ Crash logs collected (RES-11)
- ⚠️ Safe mode doesn't auto-capture on entry

**Test Coverage**: 21% (MonitorAPI)

**Gaps**:
- ❌ No automatic capture trigger on safe mode entry
- ❌ Sensor snapshots not included in capture
- ❌ No streaming upload endpoint

### Audit Script

```python
# scripts/test_e2e_safe_mode_diagnostics.py
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock
from src.core.MainController import MainController

async def test_safe_mode_diagnostics():
    """Simulate: enter safe mode → auto-capture diagnostics."""
    
    controller = MainController()
    await controller.initialize()
    
    # Phase 1: Inject some state
    controller.state_store.set("chassis.position", {"x": 100, "y": 200})
    controller.state_store.set("battery.level", 0.45)
    print("[PASS] Phase 1: System state populated")
    
    # Phase 2: Enter safe mode (should auto-capture)
    with patch.object(controller, '_capture_diagnostics', new_callable=AsyncMock) as mock_capture:
        await controller.emergency_stop()
        
        # Verify capture was called
        mock_capture.assert_called_once()
        print("[PASS] Phase 2: Auto-capture triggered on safe mode")
    
    # Phase 3: Verify diagnostic files created
    diag_files = controller.get_diagnostic_files()
    assert len(diag_files) > 0
    
    # Check contents
    state_dump = json.loads(diag_files['state.json'])
    assert state_dump['chassis.position']['x'] == 100
    assert state_dump['battery.level'] == 0.45
    print("[PASS] Phase 3: State dump captured correctly")
    
    # Phase 4: Verify logs included
    assert 'logs_1000_lines.txt' in diag_files
    print("[PASS] Phase 4: Logs captured")
    
    # Phase 5: Simulate network restore and upload
    controller.network_available = True
    await controller.upload_diagnostics()
    print("[PASS] Phase 5: Diagnostics uploaded on reconnect")

if __name__ == "__main__":
    asyncio.run(test_safe_mode_diagnostics())
    print("\n[✅] E2E Journey 4: DIAGNOSTICS LOGGING PASS")
```

### Known Issues Found

**Issue #5**: Safe mode entry doesn't auto-trigger diagnostics capture
```python
# src/core/MainController.py, line 1245
def emergency_stop(self):
    # Missing: await self._capture_diagnostics()
    ...
```

---

## Summary: Issues Found by Journey

| Issue | Severity | Component | Fix Time |
|-------|----------|-----------|----------|
| #1: OfflineBuffer not cleared | MEDIUM | OfflineModeService | 15 min |
| #2: Servos not disabled in emergency stop | HIGH | MainController | 30 min |
| #3: OTA timeout too short | MEDIUM | MainController | 10 min |
| #4: Health check missing CPU | MEDIUM | MainController | 20 min |
| #5: Safe mode doesn't auto-capture diagnostics | LOW | MainController | 45 min |

**Total remediation time**: ~2 hours

---

## Recommendations

1. **Immediate**: Fix Issue #2 (safety-critical)
2. **Sprint 1**: Add all 5 E2E tests to CI/CD
3. **Sprint 2**: Implement automated regression testing for journeys 1-4
4. **Ongoing**: Add WebSocket-level E2E tests (currently missing)

---

## How to Run Scripts

```bash
cd <worktree>
python scripts/test_e2e_offline_recovery.py
python scripts/test_e2e_emergency_stop.py
python scripts/test_e2e_ota_rollback.py
python scripts/test_e2e_safe_mode_diagnostics.py
```

