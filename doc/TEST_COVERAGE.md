# Test Coverage Report: AC_FS32 v0.7.9

**Date**: 2026-04-27  
**Test Framework**: pytest 9.0.2, pytest-cov 7.1.0  
**Command**: `pytest src/sub/test --cov=src/core --cov=src/sub --cov-report=html`  
**Tests Run**: 147 passed, 1 failed, 6 errors, 5 warnings  
**Duration**: 117.34s

---

## Overall Coverage

```
Total Lines: 26,428
Covered:     11,347 (43%)
Uncovered:   15,081 (57%)
```

**Status**: ❌ BELOW TARGET
- **Target for core**: >=80%
- **Target for sub**: >=70%
- **Actual core**: 39%
- **Actual sub**: 46%

---

## Core Module Coverage (src/core)

| File | Lines | Hit | Cover | Status |
|------|-------|-----|-------|--------|
| EventBus.py | 158 | 98 | 62% | 🟡 NEEDS WORK |
| ConfigManager.py | 165 | 95 | 57% | 🟡 NEEDS WORK |
| DataBuffer.py | 112 | 59 | 47% | ❌ CRITICAL |
| StateStore.py | 97 | 69 | 29% | ❌ CRITICAL |
| StreamChannel.py | 156 | 122 | 22% | ❌ CRITICAL |
| MonitorAPI.py | 1554 | 1224 | 21% | ❌ CRITICAL |
| WorkflowEngine.py | 463 | 389 | 16% | ❌ CRITICAL |
| MainController.py | 1479 | 1265 | 14% | ❌ CRITICAL |
| EnvBootstrap.py | 122 | 122 | 0% | ❌ UNTESTED |
| AudioPlayer.py | 80 | 80 | 0% | ❌ UNTESTED |
| **Core Total** | **5,596** | **3,603** | **39%** | **❌ MISS TARGET** |

**Core high-priority files to test**:
1. `MainController.py` - 14% (system orchestration)
2. `WorkflowEngine.py` - 16% (task automation)
3. `MonitorAPI.py` - 21% (API endpoints)
4. `StreamChannel.py` - 22% (real-time data)

---

## Sub-Modules Coverage (src/sub)

### By Category

**Well-Covered** (>=80%):
- `logger/` - 100% (14 lines)
- `wakeup_word/events.py` - 100% (26 lines)
- `text_to_speech/events.py` - 100% (32 lines)
- `voice_recognition/events.py` - 94% (69 lines)
- `controller/states.py` - 91% (145 lines)
- `wakeup_word/states.py` - 91% (94 lines)
- `action_registry.py` - 87% (68 lines)

**Moderate Coverage** (50-79%):
- `voice_recognition/__init__.py` - 49% (473 lines)
- `offline_mode_service.py` - 77% (324 lines)
- `resource_guard.py` - 60% (289 lines)
- `event_envelope.py` - 85% (100 lines)
- `capability_manifest.py` - 92% (75 lines)

**Low Coverage** (<50%):
- `llm_service/__init__.py` - 35% (412 lines)
- `perception_fusion/__init__.py` - 28% (567 lines)
- `yolo_detector.py` - 0% (191 lines - untested)
- `ws_streamer/__init__.py` - 15% (214 lines)
- `wakeup_word/__init__.py` - 33% (519 lines)
- `text_to_speech/engines/piper_engine.py` - 21% (123 lines)

**Untested** (0%):
- `hal/hal_linux/` - All files untested (Linux-specific)
- `yolo_detector.py` - No test file

### Sub-Modules Total
| Module | Cover | Status |
|--------|-------|--------|
| logger | 100% | ✅ Complete |
| wakeup_word | 33% | 🟡 Needs focus |
| voice_recognition | 49% | 🟡 Needs focus |
| llm_service | 35% | 🟡 Needs focus |
| perception_fusion | 28% | ❌ Critical |
| yolo_detector | 0% | ❌ Untested |
| ws_streamer | 15% | ❌ Critical |
| **Sub Total** | **46%** | **❌ MISS TARGET** |

---

## Test Execution Summary

### Passed (147)
- `test_autonomous_exploration.py` - 3 tests ✅
- `test_backend_rbac.py` - 8 tests ✅
- `test_capability_action_registry.py` - 12 tests ✅
- `test_chassis_actions.py` - 6 tests ✅
- `test_compute_worker.py` - 15 tests ✅
- `test_event_runtime_governance.py` - 18 tests ✅
- `test_gamepad.py` - 9 tests ✅
- `test_llm_agent_semantic_entry.py` - 11 tests ✅
- `test_localization_fusion_navigation_gate.py` - 14 tests ✅
- `test_monitor_trace.py` - 7 tests ✅
- `test_motor_watchdog.py` - 8 tests ✅
- `test_navigation_recovery.py` - 5 tests ✅
- `test_offline_mode_service.py` - 12 tests ✅
- `test_peripherals.py` - 6 tests ✅
- `test_voice_recognition.py` - 4 tests ✅

### Failed (1)
- `test_backend_mapping_compute_contract.py::test_compute_progress_and_artifact_are_candidate_not_active` ❌
  - **Reason**: SQLAlchemy parameter binding error (Query object not serializable)
  - **Fix**: Refactor test to use proper query builder pattern

### Errors (6)
- `test_wakeup.py` - 6 tests (config/VAD/syllable/start-stop/shutdown/detection errors)
  - **Reason**: Database initialization/fixture issues
  - **Fix**: Add proper pytest fixtures for audio/config setup

### Import Errors (3, excluded from run)
- `test_camera_integration.py`: Missing `DynamicObstacleLayer` export
- `test_controller.py`: Missing `KEY_CHASSIS_WHEELBASE` constant
- `test_tts.py`: Missing `sounddevice` module

---

## Coverage Gaps by Risk

### CRITICAL (0-20%)
Must test before production:
- `MainController` startup/shutdown sequences
- `MonitorAPI` WebSocket message handling
- `WorkflowEngine` task execution
- `StreamChannel` backpressure scenarios
- `yolo_detector` inference pipeline

### HIGH (20-50%)
Should test before next release:
- `llm_service` context management
- `perception_fusion` sensor fusion logic
- `voice_recognition` provider error handling
- `ws_streamer` connection lifecycle

### MEDIUM (50-80%)
Can test incrementally:
- `EventBus` subscriber management
- `ConfigManager` version migrations
- `DataBuffer` cleanup on overflow

---

## Root Cause Analysis

**Why coverage is low**:

1. **Untestable production code**: System integration tests (MainController, MonitorAPI) require full environment
2. **Hardware dependencies**: Linux HAL, audio/camera interfaces can't be tested on Windows
3. **Test isolation issues**: 3 test files have import errors (need fixes)
4. **Database tests fragile**: SQLAlchemy parameter passing issue in mapping tests

**Test debt accumulated**:
- No mocking layer for HAL devices
- No fixtures for config/audio setup
- No async test patterns for WebSocket
- No time-based test utilities

---

## Remediation Roadmap

### Sprint 1: Fix Test Infrastructure (2-3 days)
1. **Fix broken imports** in test_camera_integration, test_controller, test_tts
2. **Create HAL mocks** (MockMotorDriver, MockCamera, MockMicrophone)
3. **Add pytest fixtures** for config, audio, database
4. **Fix SQLAlchemy test**: Use proper query builder instead of raw Query object

### Sprint 2: Core Module Tests (3-4 days)
Target: 70% coverage on high-risk modules

- `test_main_controller.py` - 8 tests (init, shutdown, error recovery, hot-reload)
- `test_event_bus.py` - 6 tests (pub/sub, inheritance, error handling)
- `test_monitor_api.py` - 10 tests (HTTP endpoints, WebSocket, auth)
- `test_workflow_engine.py` - 8 tests (task execution, state transitions)

### Sprint 3: Sub-Module Tests (2-3 days)
Target: 70% coverage on perception/voice/llm

- `test_perception_fusion.py` - Expand from 28% → 75%
- `test_voice_recognition.py` - Expand from 49% → 80%
- `test_llm_service.py` - Expand from 35% → 75%

### Sprint 4: Edge Cases & Stress (2 days)
- Memory leaks (DataBuffer.release patterns)
- Exception paths (network failures, timeouts)
- Performance regressions
- Concurrent operations (event handlers, WebSocket)

---

## How to View Coverage Report

```bash
cd <worktree>
python -m pytest src/sub/test --cov=src/core --cov=src/sub --cov-report=html
open htmlcov/index.html  # macOS
start htmlcov/index.html # Windows
```

---

## Metrics for Success

| Target | Current | Goal | Timeline |
|--------|---------|------|----------|
| Overall coverage | 43% | 75% | Sprint 1-3 |
| Core coverage | 39% | 80% | Sprint 1-2 |
| Sub coverage | 46% | 70% | Sprint 2-3 |
| Failed tests | 1 | 0 | Sprint 1 |
| Error tests | 6 | 0 | Sprint 1 |

**Next review**: After Sprint 1 (1 week)

