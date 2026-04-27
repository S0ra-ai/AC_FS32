# Resilience Handbook: AC_FS32 v0.7.9

**Version**: 1.0  
**Audience**: Operations, deployment, field support engineers  
**Scope**: Runbooks for crash recovery, safe mode, offline ops, OTA rollback

---

## Overview

This handbook provides step-by-step procedures for maintaining AC_FS32 in the field:
- Process crash recovery (automatic and manual)
- Safe mode entry and exit
- Remote rescue and diagnostics
- Offline buffering and reconnection
- OTA rollback procedure
- Disaster recovery checklist

**Key Principle**: **Graceful degradation** - Robot continues core functionality even under partial failure.

---

## Runbook 1: Process Crash Recovery

### Automatic Recovery (WatchdogService)

**Detection**: WatchdogService monitors MainController every 5 seconds

**Flow**:
```
MainController.heartbeat() missing
        ↓ (timeout 10s)
[ALERT] FatalSubsystemErrorEvent published
        ↓
MainController.restart() called
        ↓ (init sequence 3-5 seconds)
[OK] MainController responsive again
```

**Expected Behavior**:
- ✅ System down <15 seconds
- ✅ All submodules re-initialized fresh
- ✅ State recovered from StateStore (persistent)
- ✅ Offline buffer flushed on reconnect (if buffered during crash)

### Manual Recovery (If Auto-Restart Fails)

**Situation**: Robot unresponsive, Web UI not loading

**Steps**:

1. **Check network**
   ```bash
   ping <robot_ip>
   # Should respond; if not, power cycle
   ```

2. **SSH into robot** (if network OK)
   ```bash
   ssh robot@<robot_ip>
   ```

3. **Check process status**
   ```bash
   # If using systemd
   systemctl status ac-fs32
   # If using NSSM (Windows)
   sc query ac-fs32
   ```

4. **Check logs**
   ```bash
   tail -f /var/log/ac-fs32/system.log
   # Look for exceptions, memory errors, segfaults
   ```

5. **Restart service**
   ```bash
   # Linux
   systemctl restart ac-fs32
   
   # Windows
   net stop ac-fs32
   net start ac-fs32
   ```

6. **Verify recovery** (wait 10 seconds)
   ```bash
   curl http://localhost:8000/api/system/status
   # Should return 200 OK with uptime < 20 seconds
   ```

7. **Check submodule health**
   ```bash
   curl http://localhost:8000/api/modules
   # All modules should show "running" status
   ```

**Troubleshooting**:

| Symptom | Cause | Fix |
|---------|-------|-----|
| Process keeps restarting | Init loop, infinite error | Check logs, restart in safe mode |
| Out of memory (OOM) | OfflineBuffer unbounded | Kill process, clear buffer cache, restart |
| Port 8000 in use | Zombie process | `lsof -i :8000` and `kill -9` PID |
| Logs not found | Disk full | Delete old logs: `rm /var/log/ac-fs32/archive/*` |

---

## Runbook 2: Safe Mode Entry & Exit

### Manual Safe Mode Entry

**Trigger**: Operator detects danger (obstacle, unintended motion, etc.)

**Steps**:

1. **Via Emergency Stop Button** (Physical)
   - Press red button on front of chassis
   - All motors immediately stop
   - Safe mode lock engaged (no commands accepted)

2. **Via API** (Remote)
   ```bash
   curl -X POST http://robot:8000/api/system/emergency_stop
   ```

3. **Verify Safe Mode**
   ```bash
   curl http://robot:8000/api/system/status
   # Should show "mode": "SAFE"
   ```

**Expected Behavior**:
- ✅ Motors disabled <100ms
- ✅ Sensors still active (read-only)
- ✅ Diagnostics captured to disk
- ✅ Command lockout engaged

**What Happens Next**:
- Robot stays in safe mode until manually exited
- Operator can inspect hardware, clear obstacles
- Optionally restart single module or full system

### Safe Mode Exit

**Prerequisites**:
- Hazard cleared
- Robot safe to move
- Operator ready

**Steps**:

1. **Resume from API**
   ```bash
   curl -X POST http://robot:8000/api/system/resume_safe_mode
   ```

2. **Verify Operational**
   ```bash
   curl http://robot:8000/api/system/status
   # Should show "mode": "ONLINE"
   ```

3. **Check Motor Response**
   ```bash
   # Send test motor command
   curl -X POST http://robot:8000/api/control/action \
     -H "Content-Type: application/json" \
     -d '{"action_type": "move", "params": {"motors": [[1, 0.1], [2, 0.1], [3, 0.1], [4, 0.1]]}}'
   ```

**Troubleshooting**:

| Issue | Fix |
|-------|-----|
| Resume fails (timeout) | Check motor driver connection (serial cable) |
| Motors don't respond | Restart motor driver: `curl -X POST http://robot:8000/api/modules/controller/restart` |
| Safe mode re-triggered | Check WatchdogService health; may indicate deeper issue |

---

## Runbook 3: Remote Rescue (Degraded Connectivity)

### Scenario: Robot Lost Network, Can't SSH

**Situation**: Robot in field, WiFi connection lost, can't SSH. Must recover remotely.

**Prerequisites**:
- Last known position
- Offline mode enabled in config
- Manual/autonomous recovery options

**Steps**:

1. **Assume Offline Mode Active** (should trigger automatically on network loss)
   - Robot buffers all state changes locally
   - Continues autonomous operation if task queued
   - All sensor data cached

2. **Wait for Network Restoration** (or manually re-connect)
   ```bash
   # From ops center, try ping periodically
   ping <robot_ip>  # Every 30s
   ```

3. **On Reconnection, Verify State Sync**
   ```bash
   curl http://robot:8000/api/system/status
   # Check: is buffer flushed to backend?
   ```

4. **Inspect Offline Buffer** (diagnostics)
   ```bash
   curl http://robot:8000/api/diagnostics/logs?level=error
   # Look for any errors during offline period
   ```

5. **Resume Interrupted Task** (if applicable)
   ```bash
   curl http://robot:8000/api/workflow/<workflow_id>
   # Check status; resume if queued
   ```

### If Still Unresponsive After Reconnect

**Escalation Steps**:

1. **Check if Emergency Stop Stuck**
   ```bash
   curl http://robot:8000/api/system/status | grep mode
   # If mode = "SAFE", robot may have triggered e-stop during offline
   ```

2. **Send Remote Rescue Signal** (RES-06)
   ```bash
   # Trigger safe mode diagnostics capture
   curl -X POST http://robot:8000/api/system/capture_diagnostics
   
   # Download captured files
   curl http://robot:8000/api/diagnostics/download -o /tmp/robot_diagnostics.zip
   ```

3. **Analyze Diagnostics**
   ```bash
   unzip /tmp/robot_diagnostics.zip
   cat state.json
   cat logs.txt
   # Identify what failed during offline period
   ```

4. **Manual Restart (Last Resort)**
   ```bash
   # SSH if network restored
   ssh robot@<robot_ip>
   systemctl restart ac-fs32
   ```

---

## Runbook 4: Offline Buffering & Reconnection

### Understanding Offline Mode

**Activation**: Automatic on network loss (WatchdogService.check_connectivity() returns false)

**Behavior**:
- ✅ State changes buffered locally (max 10,000 entries)
- ✅ Autonomous operation continues
- ✅ API requests return cached responses
- ❌ No telemetry upload
- ❌ No external API calls

**Buffer Status**:
```bash
curl http://robot:8000/api/diagnostics/buffer_status
# Returns: {"pending_changes": 234, "max_size": 10000, "oldest_entry_age_seconds": 45}
```

### Reconnection Flow

**Trigger**: Network restored (ping succeeds, connection established)

**Automatic Flow**:
```
Network restored
        ↓
WatchdogService.check_connectivity() = true
        ↓
OfflineModeService.exit_offline_mode()
        ↓ (5-10 seconds)
Buffer flushed to backend
        ↓
State synchronized
        ↓
[OK] Full connectivity restored
```

**Verification**:
```bash
# Check mode switched
curl http://robot:8000/api/system/status | grep mode
# Should show: "mode": "ONLINE"

# Verify buffer empty
curl http://robot:8000/api/diagnostics/buffer_status
# Should show: "pending_changes": 0
```

### If Reconnection Stalls

**Symptom**: Network restored but buffer not flushed

**Diagnostic**:
```bash
# Check backend connectivity
curl -I http://<backend_ip>:5000/health
# Should return 200

# Check buffer stuck
curl http://robot:8000/api/diagnostics/buffer_status | grep pending_changes
# If > 0, buffer not flushed
```

**Fix**:
```bash
# Force manual flush
curl -X POST http://robot:8000/api/offline/flush_buffer
# Wait 5-10 seconds for network I/O

# Verify
curl http://robot:8000/api/diagnostics/buffer_status
```

---

## Runbook 5: OTA Update & Rollback

### Scenario: Deploy New Firmware Version

**Prerequisites**:
- New binary tested locally
- Checksum calculated (SHA256)
- Rollback plan in place
- No critical task running

**Steps**:

1. **Prepare OTA Package**
   ```bash
   # On build server
   NEW_VERSION="0.8.0"
   BINARY="ac-fs32-${NEW_VERSION}.tar.gz"
   
   CHECKSUM=$(sha256sum ${BINARY} | cut -d' ' -f1)
   echo "Checksum: ${CHECKSUM}"
   ```

2. **Initiate OTA Update**
   ```bash
   curl -X POST http://robot:8000/api/system/ota/initiate \
     -H "Content-Type: application/json" \
     -d '{
       "binary_url": "https://cdn.example.com/ac-fs32-0.8.0.tar.gz",
       "checksum": "'${CHECKSUM}'",
       "version": "0.8.0",
       "timeout_seconds": 60
     }'
   # Response: {"status": "update_in_progress", "update_id": "ota_123abc"}
   ```

3. **Monitor Update Progress**
   ```bash
   # Poll every 5 seconds
   curl http://robot:8000/api/system/ota/status?update_id=ota_123abc
   
   # Expected output during update:
   # {"status": "downloading", "progress": 0.45}
   # {"status": "installing", "progress": 0.75}
   # {"status": "verifying", "progress": 0.95}
   ```

4. **Health Check Phase** (30-60 seconds)
   ```bash
   # Robot automatically runs health checks
   # Monitoring: CPU <80%, Memory <600MB, API responsive
   
   # Check result
   curl http://robot:8000/api/system/ota/status?update_id=ota_123abc
   # {"status": "success", "version": "0.8.0"}
   ```

5. **Verify New Version**
   ```bash
   curl http://robot:8000/api/system/status | grep version
   # Should show: "version": "0.8.0"
   ```

### If Health Check Fails → Automatic Rollback

**Symptom**: High CPU or memory after update

**Automatic Behavior**:
```
Health check fails (CPU > 80% or Memory > 600MB)
        ↓ (within 60s timeout)
Rollback triggered
        ↓
Previous version restored from backup
        ↓ (15-30 seconds)
Old version restarted and verified
        ↓
[OK] Back to previous stable version
```

**Verification**:
```bash
curl http://robot:8000/api/system/status
# Should show: "version": "0.7.9" (previous)
# Should show: "update_failed": true
```

### Manual Rollback (If Needed)

**Situation**: Update succeeded but has bugs discovered later

**Steps**:

1. **List Available Versions**
   ```bash
   curl http://robot:8000/api/system/ota/versions
   # Returns: ["0.7.9", "0.8.0", ...]
   ```

2. **Initiate Rollback**
   ```bash
   curl -X POST http://robot:8000/api/system/ota/rollback \
     -H "Content-Type: application/json" \
     -d '{"target_version": "0.7.9"}'
   ```

3. **Wait for Completion** (similar to update, ~30-60s)
   ```bash
   watch 'curl http://robot:8000/api/system/status | grep version'
   ```

4. **Verify**
   ```bash
   curl http://robot:8000/api/system/status
   # Version should be "0.7.9"
   # Uptime should be low (<30 seconds from restart)
   ```

---

## Runbook 6: Crash Log Collection & Analysis

### Automatic Crash Logging (RES-11)

**When Triggered**:
- Unhandled exception
- Segmentation fault
- Out of memory
- Timeout > 30s

**Files Created**:
```
/var/log/ac-fs32/crashes/
  ├── crash_20260427_120530_pid1234.json
  ├── crash_20260427_120530_pid1234.log
  └── crash_20260427_120530_pid1234_traceback.txt
```

### Retrieving Crash Reports

**Option 1: Via API**
```bash
curl http://robot:8000/api/diagnostics/crashes?limit=10
# Returns: [
#   {
#     "crash_id": "crash_20260427_120530_pid1234",
#     "timestamp": 1704067230.123,
#     "exception": "MotorTimeoutError",
#     "traceback": "...",
#     "pid": 1234
#   }
# ]
```

**Option 2: Via SSH**
```bash
ssh robot@<robot_ip>
tail -f /var/log/ac-fs32/crashes/crash_*.log
```

**Option 3: Download All Crashes**
```bash
curl http://robot:8000/api/diagnostics/download_crashes -o crashes.zip
unzip crashes.zip
```

### Analyzing Crash Logs

**Example Crash Log**:
```json
{
  "crash_id": "crash_20260427_120530_pid1234",
  "timestamp": 1704067230.123,
  "version": "0.7.9",
  "uptime_seconds": 3456,
  "exception": "MotorTimeoutError",
  "message": "Motor driver serial timeout after 5s",
  "traceback": [
    {
      "file": "src/core/hal/motor_driver.py",
      "line": 89,
      "function": "send_command",
      "code": "response = self.serial.read_until(timeout=5)"
    },
    ...
  ],
  "system_state": {
    "memory_mb": 450,
    "cpu_percent": 85,
    "network_connected": true
  }
}
```

**Diagnosis**: Motor driver serial timeout → Check USB cable, restart motor module

---

## Runbook 7: Resource Monitoring & Thresholds

### Key Metrics to Monitor

| Metric | Warning | Critical | Action |
|--------|---------|----------|--------|
| Memory (MB) | >500 | >600 | Restart module, check for leaks |
| CPU (%) | >75 | >95 | Check task queue, restart slow module |
| Disk (%) | >80 | >95 | Archive old logs, delete cache |
| Battery (%) | <30 | <10 | Return to dock, schedule charge |
| Latency p99 (ms) | >100 | >200 | Reduce event rate, check network |
| Module restart count | >3/hour | >5/hour | Investigate crashes, manual fix |

### Setting Up Alerts

**Via API Monitoring Endpoint**:
```bash
# Poll every 30 seconds
curl http://robot:8000/api/system/status

# Parse and alert if thresholds exceeded
if memory_mb > 600:
  log_alert("CRITICAL: Memory exhaustion")
  trigger_escalation()
```

**Example Monitoring Script**:
```bash
#!/bin/bash
while true; do
  STATUS=$(curl -s http://robot:8000/api/system/status)
  MEM=$(echo $STATUS | jq .memory_mb)
  CPU=$(echo $STATUS | jq .cpu_percent)
  
  if [ $(echo "$MEM > 600" | bc) -eq 1 ]; then
    echo "ALERT: Memory critical (${MEM}MB)" | mail ops-team@example.com
  fi
  
  sleep 30
done
```

---

## Runbook 8: Disaster Recovery Checklist

### Scenario: Complete System Failure in Field

**Setup**: Robot unresponsive, network lost, hardware possibly damaged.

**Steps** (in order):

- [ ] **Phase 1: Stabilize** (5 minutes)
  - [ ] Power cycle robot (hold power button 10s)
  - [ ] Wait 30s for system boot
  - [ ] Try SSH / network connectivity
  - [ ] Check for physical damage (no burn marks, cables intact)

- [ ] **Phase 2: Assess** (10 minutes)
  - [ ] `curl http://robot:8000/api/system/status` (check uptime, mode)
  - [ ] `curl http://robot:8000/api/modules` (list module health)
  - [ ] `curl http://robot:8000/api/diagnostics/logs?level=error` (last 100 errors)
  - [ ] `ssh robot@<robot_ip>` (if network OK, check syslog)

- [ ] **Phase 3: Isolate** (5 minutes)
  - [ ] If motor driver dead: Disable motor module (`POST /api/modules/controller/stop`)
  - [ ] If camera failed: Disable perception (`POST /api/modules/perception_fusion/stop`)
  - [ ] If battery critical: Enable safe mode only (`POST /api/system/emergency_stop`)
  - [ ] Document which systems failed

- [ ] **Phase 4: Recover** (30 minutes)
  - [ ] **Option A (Partial)**: Restart failed module
    ```bash
    curl -X POST http://robot:8000/api/modules/<module_name>/restart
    ```
  - [ ] **Option B (Full)**: Restart entire system
    ```bash
    ssh robot@<robot_ip> && systemctl restart ac-fs32
    ```
  - [ ] **Option C (Nuclear)**: Restore from backup image (1-2 hours)
    ```bash
    # Reflash SD card / drive from backup
    dd if=backup_image.img of=/dev/sda
    ```

- [ ] **Phase 5: Validate** (10 minutes)
  - [ ] Verify system uptime < 60s (`/api/system/status`)
  - [ ] Test motor movement (slow)
  - [ ] Verify telemetry flowing to backend
  - [ ] Check for new crash logs

- [ ] **Phase 6: Document** (5 minutes)
  - [ ] Screenshot status page
  - [ ] Save crash logs: `curl http://robot:8000/api/diagnostics/crashes -o crashes.zip`
  - [ ] Record timeline and cause in incident log

**Total Time**: ~60 minutes  
**Success Criteria**: System operational, no safety hazards, data recovered

---

## Appendix: Common Commands

```bash
# Health check
curl http://robot:8000/api/system/status

# Module status
curl http://robot:8000/api/modules

# Recent logs
curl http://robot:8000/api/diagnostics/logs?limit=50

# Emergency stop
curl -X POST http://robot:8000/api/system/emergency_stop

# Resume from safe mode
curl -X POST http://robot:8000/api/system/resume_safe_mode

# Restart a module
curl -X POST http://robot:8000/api/modules/<module_name>/restart

# System shutdown
curl -X POST http://robot:8000/api/system/shutdown -d '{"delay_seconds": 10}'

# SSH into robot
ssh robot@<robot_ip>

# View live logs
systemctl status ac-fs32 -f  # Linux
sc query ac-fs32            # Windows

# Collect diagnostics
curl http://robot:8000/api/diagnostics/capture -o diagnostics.zip
```

---

**Last Updated**: 2026-04-27  
**Next Review**: After Wave 6 security implementation

