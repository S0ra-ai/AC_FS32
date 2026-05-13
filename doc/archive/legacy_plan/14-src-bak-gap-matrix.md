# 14 - src versus bak Car Gap Matrix

This document compares the current `src\` implementation against the confirmed `bak\car` code-truth capabilities.

## Rule

1. `bak\car` is the hardware evidence baseline.
2. `src\` production work may depend only on capabilities that are implemented in `src\` or explicitly planned from real `bak\car` evidence.
3. If `src\` contains simulation or debug substitutes, they are useful for Monitor/debug only and cannot satisfy production acceptance.
4. If `bak\car` does not prove a hardware capability, the product must expose it as unavailable until real code/config support is added.

## Executive summary

| Domain | bak capability | Current `src` state | Production gap | Priority |
|---|---|---|---|---|
| LiDAR scan | Real serial MS200/LD19/A1/G4 scan path | `core\hal\lidar_driver.py`, Linux LiDAR HAL, config and `lidar_controller` exist | Windows path is simulator/debug; production needs real-source labeling and field validation | P0 |
| LiDAR obstacle response | Reactive avoidance/follow/patrol | `src\sub\lidar_controller` mirrors bak modes and thresholds | Not unified with navigation dynamic obstacle constraints | P0 |
| LiDAR odometry | RF2O `/scan_raw` to `/odom_rf2o` exists in bak | `localization_fusion` now uses real LiDAR scan-to-scan matching plus command odom and IMU | Need field calibration and possibly full RF2O/EKF before production accuracy claims | P0 |
| EKF | bak launches IMU filter and `robot_localization` EKF | `localization_fusion` publishes a fusion/quality contract and navigation gate | Need calibrated EKF/scan-matching fusion and field thresholds | P0 |
| Command odometry | bak integrates commanded velocities | `controller` publishes `OdometryUpdateEvent` from command speed | Current config still mentions encoder fields although encoder feedback is not code-confirmed | P0 |
| SLAM/map | bak has ROS map/localization pieces; backend mapping is target | `slam` has local occupancy grid and remote/hybrid hooks | Need backend map product contract, map quality/readiness, version activation, no-go layer | P0 |
| Navigation | bak has ROS navigation-style launch references and LiDAR apps | `navigation` has A* and DWA with basic recovery plus localization/map activation gate | Missing dynamic obstacles, trace, robust recovery, and real-car localization calibration | P0 |
| Autonomous exploration | Not a single bak app, but LiDAR/map/pose pieces support it | `autonomous_exploration` now selects frontiers from SLAM grid, respects no-go zones, returns near start, saves map, and shrinks radius on recoverable failure | Need field tuning, dynamic speed policy, and user/Monitor progress surfaces | P1 |
| Camera/depth | bak ASCAMERA RGB/depth 640x480 15fps | `yolo_detector`, video HAL, fusion skeleton exist | Depth stream and camera-to-backend/user stream contract not complete | P0 |
| Perception fusion | bak has YOLO references | `perception_fusion` skeleton fuses LiDAR/vision/tracking/odom | Needs calibrated depth/world projection and navigation obstacle output | P1 |
| Battery | bak exposes voltage mV | `controller` reads battery mV and stores `chassis.battery_mv` | Need voltage thresholds, low-battery task state, return-near-start policy | P0 |
| Buttons/gamepad/SBUS | bak SDK exposes all | `teleop` supports USB inputs, pygame, STM32 gamepad and events | Need capability state, hotplug/dropout tests, Monitor trace, persisted profile validation | P1 |
| Servo feedback | bak SDK reads PWM/bus servo state | HAL has many read APIs; controller commands steering servo | Need steering servo feedback diagnostics/calibration flow; do not imply DC motor feedback | P1 |
| Motor feedback | bak has motor command only | `controller` uses command speed approximation | Remove/neutralize encoder/current assumptions from production docs/config | P0 |
| Action semantics | Not a bak concern | `llm_agent` config-driven event dispatcher exists | Need text2action router/MiniPlanner, Plan DSL, validator, PlanExecutor, correlated results | P0 |
| Streaming | bak ROS topics | `ws_streamer` only subscribes LiDAR scan today | Need normalized robot-to-backend streams for LiDAR, pose, IMU, camera, map delta, health | P0 |
| Monitor/user UI | Not a bak concern | Current web has gamepad/simulation pieces | Need source-mode labeling, task trace, map/camera/pose, module Chinese aliases | P0 |

## Detailed gaps and implementation tasks

### 1. LiDAR, localization, SLAM, and map products

Current `src` has real LiDAR HAL support on Linux and a local occupancy-grid SLAM module. It also has `remote` and `hybrid` mode flags in `config\slam.json`, but `ws_streamer` currently only sends LiDAR frames and receives a simple `map_update`.

Required work:

1. Add a production localization layer based on command odometry plus IMU plus LiDAR scan matching/RF2O-equivalent output.
2. Define pose sources explicitly: `command_odom`, `lidar_odom`, `imu`, `fused_pose`, `backend_pose`.
3. Add map product metadata: `map_id`, `map_version`, `source`, `resolution`, `origin`, `quality`, `pose_confidence`, `created_from_real_stream`, `accepted_by_car`, `accepted_by_user`.
4. Treat backend maps as suggestions until the car validates localization against them.
5. Add stale/degraded state when backend mapping or pose feedback is unavailable.
6. Keep Windows LiDAR simulator debug-only and label it as `debug` or `replay`, never `real`.

### 2. Navigation and autonomous exploration

Current `src\sub\navigation` has A* global planning and DWA local control. It can attempt backup/rotate/replan recovery, but the stuck trigger is too simple and does not yet consider localization progress, obstacle mismatch, or command-vs-pose progress.

Required work:

1. Gate navigation start on accepted map, valid pose, localization confidence, and control-source arbitration.
2. Replace "zero local planner output equals stuck" with inferred stuck detection from target progress, pose delta, obstacle state, command history, and timeout.
3. Publish structured navigation trace: plan accepted/rejected, current waypoint, recovery attempt, failure reason.
4. Feed dynamic obstacles from LiDAR/perception fusion into navigation as temporary constraints.
5. Add frontier-based autonomous exploration from current/start pose.
6. Complete exploration UX states: starting, exploring, recovering, returning, save pending, map activation pending, failed.
7. Use return-near-start first; do not plan charging dock behavior until real dock code exists.

### 3. HAL, controller, and hardware capability manifest

Current `src\sub\controller` aligns with `bak\car` Ackermann geometry and command-integrated odometry. It reads IMU and battery voltage through MotorDriver when reception is enabled. HAL supports many servo and peripheral APIs.

Required work:

1. Add a runtime hardware capability manifest from real HAL detection and `bak`-confirmed capability list.
2. Mark unconfirmed capabilities as unavailable: wheel encoder feedback, DC motor current, direct stall sensor, cliff sensor, bumper sensor, ultrasonic/ToF, SOC percentage, charging dock.
3. Remove or clearly deprecate production meaning of `encoder_resolution` and `gear_ratio` in `config\controller.json` until real encoder feedback exists.
4. Add steering servo feedback diagnostics using confirmed PWM servo read APIs where hardware supports it.
5. Add voltage-threshold configuration and low-battery events based on mV, not percentage.
6. Ensure all unavailable hardware is shown as unavailable in Monitor/user capability views instead of silently hidden or mocked.

### 4. Camera, depth, perception, and streams

`bak\car` confirms ASCAMERA RGB/depth, while current `src` has video HAL, YOLOv8 detection, and a perception fusion skeleton. Backend/user camera streaming and depth-aware world projection are not yet complete.

Required work:

1. Add camera stream contract for car-to-backend/cloud remote viewing first; direct car-to-user LAN/hotspot view is later or debug fallback.
2. Add MJPEG MVP path with 640x480 default and configurable FPS/quality.
3. Add depth frame or point-cloud stream support only when real camera HAL exposes it.
4. Calibrate camera intrinsics/extrinsics from `config\hal.json` mounts and camera parameters.
5. Convert perception results into world-frame dynamic obstacles with confidence and expiry.
6. Feed validated dynamic obstacles to navigation and Monitor overlays.

### 5. Teleop, simulation takeover, and safety arbitration

Current `teleop.py` supports USB `inputs`, Windows `pygame`, STM32 gamepad, ROG/Xbox/PS/Switch classification, trigger drive mode, and gamepad connected/disconnected events. Simulation mode exists through `system.simulation_mode`.

Required work:

1. Add a single command arbitration layer for teleop, navigation, semantic planner, backend control, and simulation takeover.
2. When entering simulation/debug page on a real platform, route gamepad and motion commands to simulation only and safe-stop or suspend real-car control first.
3. On leaving simulation/debug page, reset route state, clear latched gamepad buttons, and require explicit re-enable for real-car teleop.
4. Persist controller mappings to `config\teleop.json` or a dedicated profile config, apply immediately, and emit a mapping-changed event.
5. Add Monitor trace for input device, profile, normalized axes/buttons, command target, and final route.

### 6. Semantic planning and action execution

Current `llm_agent` provides a config-driven action registry and publishes action-result events, but success currently means event dispatch success, not real action completion. This is not enough for production workflow.

Required work:

1. Migrate `text2action` IntentRouter for deterministic Chinese hot commands.
2. Add optional isolated MiniPlanner worker for local semantic plans.
3. Define a shared Plan DSL with `task_id`, `plan_id`, `step_id`, `action_id`, risk, preconditions, expected observations, timeout, retry policy, and rollback/abort behavior.
4. Add a robot-side validator that checks capability, mode, map, pose, battery, control-source owner, and safety state before execution.
5. Add PlanExecutor that waits for real module completion/failure events where available.
6. Change action result semantics from "event dispatched" to accepted/running/succeeded/failed/rejected/timeout.
7. Send the same trace to Monitor and product backend; user frontend shows simplified task progress.

## Migration order

The requested scope is full completion, but implementation should still be staged so real-car safety and no-mock guarantees are established first.

1. Establish source-mode and hardware capability manifest so the UI/API cannot confuse real, replay, debug, and unavailable capabilities.
2. Add command arbitration and simulation takeover safety because it protects real hardware while other features are developed.
3. Complete normalized streams: LiDAR, pose, IMU, battery voltage, camera, health, map updates, gamepad/control events, and action results.
4. Add localization fusion/RF2O-equivalent pose source and map activation gates.
5. Complete backend map product contract and car-side accepted-map cache.
6. Complete navigation recovery and dynamic obstacle integration.
7. Add autonomous exploration and map lifecycle UX.
8. Migrate text2action and replace `llm_agent` dispatch semantics with PlanExecutor semantics.
9. Finish Monitor and user frontend on top of the normalized telemetry/task trace.

## Confirmed defaults for implementation

| Decision | Default |
|---|---|
| Scope | Implement all gap areas, staged by dependency and safety. |
| `config\controller.json` encoder fields | Keep them but mark as reserved/not active until real encoder feedback code exists. Do not expose them as production capability. |
| Backend mapping MVP | Build the full production-shaped contract: versioned map, pose, quality/readiness metadata, and room/space suggestions. Room suggestions are not executable until user confirmation and car-side map validation. |
| Low battery policy | Use voltage thresholds. Show battery in both user frontend and Monitor. Warn first, then safe-stop or return near start depending on active task and configured threshold. Do not show SOC percentage unless calibrated. |
| Simulation takeover | Entering simulation/debug page safe-stops or suspends real-car motion, routes all gamepad/motion inputs to simulation only, clears latched inputs on exit, and requires explicit real-car teleop re-enable. |
| Workflow detail | Monitor shows full workflow/debug graph. User frontend shows a simplified summary, confirmations, progress, battery, map/pose, camera, and final result/failure reason. |

## Acceptance rule

The gap is closed only when a real car run demonstrates:

1. real LiDAR, IMU, battery, camera, and command odometry are visible with source labels;
2. backend receives real streams and returns a versioned map product;
3. car validates and accepts a map before navigation;
4. navigation can execute, recover, safe-stop, or fail with a reason;
5. entering simulation/debug mode stops routing gamepad commands to the real car;
6. a fuzzy command becomes a validated plan and real action-result trace;
7. Monitor and user frontend display the same real task state at different detail levels.
