# 10 - Testing and Validation

## Required validation layers

1. Unit tests for pure planners, registry validation, and schema checks.
2. Module tests for navigation, SLAM, teleop, controller, semantic planner, and plan executor.
3. Recorded-real-data regression tests for stream parsing, map rendering, and task trace.
4. Backend API tests for RBAC, task streams, telemetry, map, and conversation.
5. Frontend interaction tests for task timeline, confirmation cards, and map rendering.
6. Real car field checklist for motion, stop, map, navigation, and recovery.

## No-mock acceptance policy

Mocking is allowed only inside isolated unit tests where the test name, fixture, and environment clearly state it is a test. It is not allowed as a production implementation strategy or acceptance substitute.

Production acceptance must not pass with:

1. fake device online status
2. fake map or fake pose
3. fake camera frames
4. fake telemetry
5. fake action results
6. fake voice/semantic responses that bypass the real backend/robot contract
7. silent fallback to success when the real dependency fails
8. hardcoded vague responses that bypass the real planner/backend/robot code path

Allowed validation data:

1. real car data from live hardware
2. real backend services running locally or on LAN
3. recorded replay files captured from real hardware for deterministic development tests, labeled as replay

If a dependency is not available, the expected behavior is an explicit degraded/unavailable state plus safe stop where relevant.

Production completion evidence:

1. Every production feature needs a real-car run bundle before it is considered accepted.
2. The run bundle includes config snapshot, logs, task trace, map/video evidence where relevant, version IDs, and failure records.
3. `source_mode` must mark real/replay/debug/mock data.
4. Replay/debug/mock evidence can support regression and debugging, but cannot count as production acceptance success.

Simulation and replay boundary:

1. Simulation entry is Monitor/development mode only.
2. Entering simulation safe-stops the real car and routes relevant inputs to simulation.
3. Replay data is for debugging and regression only.
4. Replay and simulation cannot count as production acceptance success.
5. `source_mode` must be visible in API, UI, logs, and trace for real/replay/debug/sim data.
6. Production-critical paths require simulation tests plus real-car run bundle evidence.

## Robot-side test cases

| Test | Purpose |
|---|---|
| `test_navigation_recovery.py` | DWA failure triggers replan/recovery/abort |
| `test_navigation_dynamic_obstacles.py` | fused obstacles influence local/global planning |
| `test_debug_source_labeling.py` | debug/replay frames are visibly labeled and cannot pass as real car data |
| `test_action_registry_validation.py` | every action maps to event/workflow and valid params |
| `test_plan_executor.py` | success, failure, timeout, retry, abort, watcher |
| `test_semantic_local_router.py` | text2action local router handles offline stop/pause/return/simple commands |
| `test_semantic_local_mini_planner.py` | optional edge MiniPlanner returns valid registry actions or explicit unavailable |
| `test_semantic_worker_isolation.py` | local planner timeout/cancel does not block control or safety paths |
| `test_model_manifest_install.py` | production model manifest verifies checksum and enables only installed tiers |
| `test_model_manifest_rollback.py` | failed model update rolls back to previous usable artifact |
| `test_slam_map_lifecycle.py` | map start/update/save/load/reset states |
| `test_teleop_gamepad_dropout.py` | disconnect/reconnect and safe stop |
| `test_hardware_capability_manifest.py` | capabilities absent from `bak\` audit are reported unavailable, not mocked |

## Backend tests

1. User cannot access unshared device.
2. Viewer cannot send control command.
3. Operator can control assigned device.
4. Conversation task emits task_id, action_id, and trace.
5. Robot action result updates backend task state.
6. Telemetry stream broadcasts to subscribed clients.
7. Map update stream reaches frontend subscriber.

## Frontend acceptance

1. User can login and select a device.
2. User can send text/voice command and see a simplified task timeline.
3. Ambiguous commands show candidate plans and wait for user selection.
4. Risky movement shows confirmation and cancels on timeout.
5. Stop/pause/cancel controls are visible during active movement tasks.
6. Map page renders occupancy grid, robot pose, planned path, and confirmed room/space labels.
7. Conversation/task surface hides debug internals and shows user-facing status/result/failure reason.

## Monitor acceptance

1. Shows Chinese module aliases and raw module IDs.
2. Shows event aliases and filters key event types.
3. Shows StateStore diff and HAL status.
4. Shows source mode and whether controls target real hardware or debug/replay tooling.
5. Shows semantic plan DAG, step status, observations, watcher triggers, retries, and replans.
6. Exports diagnostic package.
7. Manual fuzzy-command debugging runs through the real backend semantic planner, Action Registry, robot validator, PlanExecutor, and action-result path.
8. Monitor can run the full plan or single-step actions like a debugger.
9. Real-car execution from Monitor requires operator permission and explicit confirmation for motion/high-risk actions.
10. Failed motion actions abort and safe-stop; non-motion actions follow retry policy and then surface real error details.

## Field checklist

1. Boot robot with `minimal_car` profile.
2. Verify emergency stop.
3. Verify teleop movement and stop.
4. Start autonomous exploration mapping and verify user confirmation is required before saving/activation.
5. Verify exploration speed changes with LiDAR/depth/perception obstacle density and localization confidence, and never exceeds configured safe limits.
6. Verify exploration completion requires empty frontier queue, stable localization, and return near start/dock pose.
7. Verify recoverable exploration failure shrinks the exploration area and continues safely.
8. Verify uncertain hazards are treated as no-go in the first version.
9. Verify map activation requires car-side localization verification plus user confirmation.
10. Add a simple no-go zone from user frontend and verify the car applies it as a navigation constraint.
11. Set navigation goal in a simple area.
12. Add obstacle and verify slow/stop/replan behavior.
13. Verify repeated stable environment changes create a map update suggestion instead of silently changing the saved map.
14. Send voice/text command and verify plan trace.
15. Disconnect controller/network and verify safe state.
16. Verify user frontend camera uses live camera stream, not placeholder frames.
17. Verify map and pose come from live uploaded LiDAR/odometry/IMU/backend mapping data.
18. Verify backend action result reflects robot acknowledgement/result, not only MQTT send success.
19. Verify unsupported module actions are reported as unsupported/unavailable with reasons, not fake success.
20. Verify Monitor single-step execution uses the same robot-side validator/executor path as full execution.
21. Verify offline local text/voice commands use the real local router/MiniPlanner path and do not call backend services.
22. Verify local planning failure while offline returns a clear unsupported/unavailable response and supported command suggestions.
23. Verify production model artifacts are installed from approved COS manifest and match development artifact checksums.
24. Verify administrator can see current planning mode, install enhanced mode, and roll back without exposing raw model jargon to ordinary users.
25. Verify localization uses command odometry + IMU/EKF + LiDAR scan matching, not unimplemented wheel encoder feedback.
26. Verify motor-current/stall, cliff/drop, bumper/collision, ultrasonic/ToF, battery percentage, and charging dock features are unavailable unless real code support is added.
27. Export a run bundle with config snapshot, logs, task trace, map/video evidence where relevant, version IDs, and failure records.
28. Verify simulation takeover safe-stops the real car, routes inputs to simulation, and restores real-car controls only after explicit re-enable.
29. Verify replay/debug/sim data is visibly labeled and cannot satisfy production acceptance gates.
