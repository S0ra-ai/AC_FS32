# 05 - Car Capability Completion

## Principle

Before a broad architecture rewrite, finish the car-side behavior loop that makes the platform useful and safe:

```text
sensor uplink -> backend map building -> versioned map feedback
car caches map -> local pose/navigation/avoidance -> move -> observe -> recover -> stop
backend map/pose/status stream -> user frontend and Monitor
```

Confirmed split: backend performs map building, while the car keeps real-time localization, navigation, obstacle avoidance, hardware control, and safety logic. The car uploads raw/semiraw data and consumes versioned backend map/pose products, but once a usable map is cached it must not depend on backend latency for real-time operation.

Hardware planning follows `13-bak-hardware-code-audit.md`: capabilities not backed by `bak\` code are unavailable until implemented. In particular, true wheel encoder feedback, DC motor current, direct stall sensing, cliff/drop sensors, bumper/collision switches, ultrasonic/ToF hazard sensors, and charging dock homing are not confirmed by the current `bak\car` code.

## Priority 0: Safety and mode isolation

1. Ensure emergency stop always wins over teleop, navigation, semantic plans, workflows, and backend commands.
2. Ensure Monitor debug tools cannot accidentally drive real hardware unless explicitly connected to a real car session with operator permission.
3. Add trace events when a command is rejected because the robot is not in a safe real-car control state.
5. If backend map/pose stream is unavailable before a usable map is cached, block map-dependent autonomous tasks.
6. If backend becomes unavailable after a usable map is cached, continue local safe operation with stale/degraded indicators and backend alarm.

## Priority 1: Navigation recovery

Add a structured recovery layer:

1. Detect stuck state by repeated local planner failure, low progress, command-vs-localization mismatch, or oscillating heading.
2. If stuck for N cycles, trigger global A* replan.
3. If replan fails, execute bounded recovery:
   - stop
   - reverse short distance if safe
   - rotate/search clear heading
   - replan
4. If recovery fails after configured attempts, abort with clear reason.
5. Publish debug trace for Monitor and user task timeline.

Suggested files:

```text
src/sub/navigation/recovery.py
src/sub/navigation/events.py
src/sub/test/test_navigation_recovery.py
```

## Priority 2: Dynamic obstacle integration

1. Feed fused obstacles into navigation local planner and global map inflation.
2. Keep reactive LiDAR avoidance as a safety layer, not as the only obstacle strategy.
3. Use depth camera only as an auxiliary obstacle/perception input after real integration; LiDAR remains the confirmed primary obstacle input.
4. Treat unconfirmed hazard sensors as unavailable and show that state in Monitor.
5. Publish obstacle overlays for Monitor and user map views.
6. Define ownership:
   - SLAM/map: persistent static map.
   - Perception fusion: dynamic obstacles and tracked objects.
   - Navigation: path and safe velocity choice.
   - LiDAR controller: immediate reactive safety and behavior modes.

## Priority 3: Map lifecycle

1. Make map state explicit: no map, autonomous exploring, uploading, backend mapping, localization verifying, pending user save, active, stale, map save failed.
2. First mapping flow is autonomous exploration; user only confirms save/activation.
3. Map becomes navigation-usable only after car-side localization verification and user confirmation.
4. Add backend map quality indicators: updated cell count, last update time, sensor frame rate, pose quality, drift warning.
5. Add local cached map state: no map, syncing, active, stale, rejected, degraded.
6. Ensure navigation refuses `move.goto` only when no usable local map/localization exists; stale backend sync alone should not stop local safe operation.
7. Add backend/frontend map update stream and Monitor map debug overlay.
8. Define how accepted backend map versions are converted into local navigation constraints.
9. Cache confirmed room/space annotations and simple no-go zones together with the accepted map version.
10. Reject or mark stale any room/space annotation whose parent map version is rejected or no longer active.
11. Resolve user navigation commands by confirmed space name plus optional target point, then run local path validation before moving.
12. Backend may suggest spaces after the map is saved; user can confirm and name spaces over time.

Implementation progress:

1. `localization_fusion` now publishes a fusion/quality contract from command odometry, IMU, LiDAR scan-to-scan matching, and accepted-map state.
2. `navigation` now refuses goals unless fused pose quality, SLAM map readiness, and accepted-map gates pass; if the gate fails during execution, navigation stops and marks the task failed.
3. `navigation` now consumes LiDAR/perception-fusion dynamic obstacles as TTL-scoped local planner constraints and records no-progress/local-planner-zero failure reasons before recovery.
4. This is not a fully calibrated production RF2O/EKF replacement yet. It establishes a real scan-matching contract and safe gate while leaving field calibration and threshold tuning as the next field-readiness gap.

Autonomous exploration policy:

1. Use robot-vacuum-style frontier exploration from the current pose or dock/start pose; do not require the user to draw a boundary first.
2. Respect already configured no-go zones and inferred unsafe boundaries.
3. Use dynamic speed based on obstacle density, localization confidence, map quality, and recovery state.
4. Fully autonomous exploration is the target; user sees progress/result and can stop, but does not need to supervise continuously.
5. Completion condition: exploration queue empty, localization stable, and robot returns near the start pose. Dock return is later work because dock homing is not confirmed by code.
6. On failure, shrink the exploration region and continue where safe.
7. Unknown or uncertain hazard areas are treated as no-go in the first version.

Implementation progress:

1. `autonomous_exploration` now implements frontier selection from SLAM grid data, no-go filtering, return-to-start completion, map-save trigger, and recoverable failure radius shrink.
2. Tests cover frontier dispatch, no-go filtering, return/save, and shrink-on-navigation-failure behavior.
3. Remaining field work: dynamic speed policy, low-battery return policy, and user/Monitor visualization of exploration progress.

## Priority 4: SLAM drift handling

Short term:

1. Treat current robot-side occupancy grid as a fallback/dev aid, not the primary production map builder.
2. Document current backend occupancy-grid limits.
3. Add map quality/drift warnings.
4. Add recorded-real-data replay tests for uplink frame -> backend map -> frontend render behavior, clearly marked as regression tests only.

Robot-vacuum-style offline map usage:

1. Mapping can use backend compute to produce a higher-quality map and room/space suggestions.
2. Once accepted, map, pose anchor metadata, confirmed spaces, no-go/safety zones, and key configuration are cached on the car.
3. The car performs local localization, local path validation, coverage/navigation execution, obstacle avoidance, and safety without a permanent backend connection.
4. Offline environment changes update only a temporary obstacle/avoidance layer, not the accepted global map.
5. The car can sync temporary-layer summaries and map-change evidence later; backend can suggest map updates after repeated stable changes.
6. Stable environment changes require user confirmation before updating the saved map.
7. If offline during a new mapping session, the car may record map increments for later backend processing, but must clearly label the map as pending sync and not pretend backend map quality is available.
8. User-facing offline behavior should resemble a robot vacuum: cached map works locally; new map improvements and remote views sync later.

Medium term:

1. Add local map version acceptance and bounded pose/map correction.
2. Add lightweight scan matching or ICP-lite for local correction if real-car drift requires it.
3. Consider external SLAM stack only after the current pipeline is measured and tested.

## Priority 5: Controller and calibration

1. Add servo target/current state keys where hardware supports feedback.
2. Keep DC motor feedback/current/encoder state unavailable until code support exists.
3. Add calibration profiles by surface/platform.
4. Add field calibration workflow exposed in Monitor.
5. Add odometry accuracy test using command odometry + IMU/EKF + LiDAR scan matching.

## Priority 6: Real-car validation and Monitor debug tooling

Simulation is not an acceptance path. Monitor may keep debug tools for UI/protocol development, but production readiness is judged only by real car plus real backend runs.

1. Keep debug tools clearly labeled and separated from real-car sessions.
2. Add source-mode labels to every stream and UI panel.
3. Use real car tests for:
   - gamepad control
   - obstacle response
   - backend map updates
   - navigation goal execution
   - emergency stop
   - semantic command to plan to action

## Acceptance criteria

1. On real car, LiDAR/odometry/IMU/camera uplink reaches backend and creates a visible map.
2. The car can run autonomous exploration and present a map for user confirmation.
3. A map is accepted only after car-side localization verification and user confirmation.
4. The car caches an accepted backend map version and can continue local navigation/avoidance if backend sync becomes temporarily stale.
5. Confirmed room/space annotations and simple no-go zones are cached on the car with their parent map version and can be used as local navigation constraints after validation.
6. User frontend shows current car position and live camera from the real device.
7. On real car, teleop, stop, map start/stop/save, navigation goal, and obstacle response are traceable in Monitor.
8. If no path exists, the robot aborts safely and reports why instead of looping silently.
9. If dynamic obstacle appears, robot slows/stops/replans according to configuration.
10. No acceptance item is satisfied by mock, fake, or simulation data.
