# 12 - Backend Mapping, Live Camera, and Position Streaming

## Confirmed direction

1. Product backend coordinates map building and owns map metadata; compute worker performs heavy map/model generation.
2. The car keeps real-time localization, navigation, obstacle avoidance, hardware control, and safety.
3. The first MVP is backend mapping plus user-side map, current position, and live camera.
4. First user viewing path is cloud/backend remote viewing. A developer-machine/LAN backend can remain a development deployment, but it is not the first user-product assumption.
5. Production behavior should be edge-first and almost offline: with cached map/config/space annotations, local navigation, avoidance, device logic, and safety continue without a permanent backend link.
6. User frontend sees live camera. Monitor owns debug overlays first.
7. First camera stream is backend/cloud-relayed MJPEG at 640x480/10fps by default. WebRTC is not planned for the current roadmap.
8. Map stream must be production-grade, not a demo-only PNG preview.
9. Mock/fake streams cannot be used for production acceptance.

## Why this split

Map building can be CPU/memory intensive and benefits from history, storage, replay, and UI integration. The product backend should coordinate sessions and store metadata, while the compute worker consumes real session data and produces candidate map artifacts. Local control and obstacle response are latency-sensitive and must remain on the car.

## Robot uplink

Robot should upload these streams with timestamps and device IDs:

| Stream | Purpose | Notes |
|---|---|---|
| LiDAR Scan | Compute/backend occupancy map | Binary/msgpack preferred |
| Command odometry / RF2O pose | Pose prediction and map update | `bak\car` confirms command-integrated odom and RF2O laser odometry; true wheel encoder feedback is not confirmed |
| IMU | Pose correction and quality checks | Include calibration status |
| RGB/depth camera JPEG/H264 | User live view and optional backend perception | `bak\car` confirms ASCAMERA RGB/depth 640x480 at 15 FPS |
| Depth/Detection results | Optional semantic map/perception overlay | YOLO/camera references exist; avoid forcing heavy CV on car until benchmarked |
| Gamepad/Control events | Trace/debug and safety audit | Not for backend real-time control loop |
| Audio/voice transcript | Task trace and semantic context | Raw audio only if explicitly needed |
| Robot state/health | Availability, degraded mode, diagnostics | Battery, CPU, stream FPS, errors |

## Backend outputs

| Output | Consumer | Purpose |
|---|---|---|
| Versioned map snapshot/delta | User frontend, Monitor, robot | Render occupancy map and feed car-side cached navigation/local map |
| Current/corrected pose | User frontend, Monitor, robot | Show car location and provide bounded correction input to car-side localization |
| Map quality | User frontend, Monitor | Warn stale or low-quality maps |
| Suggested room/space regions | User frontend, Monitor, robot after confirmation | Let users name real mapped areas and let the car cache confirmed targets |
| Suggested map updates | User frontend, Monitor, robot after confirmation | Propose saved-map changes only after repeated stable environment changes |
| Exploration status | User frontend, Monitor | Show autonomous exploration progress, frontier queue state, return-to-start state, and hazards |
| Camera stream endpoint | User frontend | Live camera view |
| Stream health | User frontend, Monitor | Show latency, FPS, and disconnect state |

## Compute worker outputs

The compute worker returns candidate products to the backend:

1. versioned map artifacts with checksum and provenance;
2. map quality/readiness score and failure reasons;
3. advisory pose products or pose corrections;
4. room/space/no-go suggestions generated from real map data;
5. exploration/frontier progress when active mapping is running;
6. job progress, stream health, and degraded/unavailable states for Monitor.

These outputs are candidates. The backend stores them, the user confirms product-facing activation/labels where required, and the robot accepts or rejects map versions locally before using them.

## Current code baseline

Existing useful pieces:

1. `src/sub/ws_streamer/__init__.py` sends LiDAR frames to backend WebSocket and receives `map_update`.
2. `backend/streaming/lidar_receiver.py` accepts robot LiDAR frames and calls `slam_processor`.
3. `backend/mapping/slam_processor.py` maintains a simple per-device occupancy grid.
4. `backend/streaming/map_broadcaster.py` can broadcast compressed binary map payloads.
5. `frontend/src/pages/map/map.vue` lists/saves maps and previews PNG images.

Current gaps:

1. No unified stream envelope for LiDAR, odometry, IMU, camera, pose, and health.
2. `ws_streamer` currently focuses on LiDAR and does not expose a first-class camera stream.
3. Backend map processor is lightweight and does not yet output robust pose quality/status or map version acceptance feedback.
4. Frontend map page does not render live binary map updates.
5. User frontend has no direct live camera page/component.
6. Backend map/control endpoints need resource-level RBAC checks.
7. Need explicit real/replay/debug source labels so frontend never mistakes mock/replay/debug data for live car data.

Implemented contract progress:

1. Backend mapping API now has mapping sessions: `POST /api/maps/{device_id}/sessions` creates a `mapping_sessions` row, a `compute_mapping_jobs` row, and returns the robot msgpack stream contract plus `/ws/monitor/{device_id}` frontend stream.
2. `RobotStreamFrame` is defined for robot uplink frames with `device_id`, `stream`, `timestamp`, `sequence`, `source_mode`, `payload`, `quality`, `session_id`, and `trace_id`.
3. Backend LiDAR receiver now accepts the stream envelope, validates `device_id` and `source_mode`, processes `lidar_scan`, and includes source/session metadata in map broadcasts.
4. Compute worker progress and artifact report endpoints are in place: `/api/maps/compute/jobs/{job_id}/progress` and `/api/maps/compute/jobs/{job_id}/artifacts`.
5. Compute artifacts are stored as candidate map products and do not auto-activate; quality gate, robot-side verification, and user confirmation remain required.
6. Frontend map page now starts mapping through `mapApi.createSession()` instead of treating a raw `mapping.start` command as a completed mapping flow.
7. Backend stream receiver now accepts `camera_frame` envelopes and stores only the latest real JPEG frame in `camera_relay`; `/api/streams/{device_id}/camera/status`, `/camera/latest`, and `/camera.mjpg` expose status/latest/MJPEG without placeholder frames.
8. Map artifact activation API now enforces quality pass, robot verification, and user confirmation before setting a candidate artifact active; old active artifacts for the same device are archived.
9. Backend now stores compute-generated room/space region suggestions and exposes report/list/confirmation APIs. Suggested regions remain non-executable until both user confirmation and car-side acceptance are recorded.

## ROS2 reference points from `bak`

Relevant files:

1. `bak\car\src\driver\ros_robot_controller\ros_robot_controller\ros_robot_controller_sdk.py`
    - STM32 serial protocol: `0xAA 0x55 Length FuncID Data CRC8`.
    - Battery, IMU, gamepad, servo, and motor packet handling.
2. `bak\car\src\driver\controller\controller\ackermann.py`
   - Ackermann parameters: wheelbase `0.145`, track width `0.133`, wheel diameter `0.067`.
   - Steering pulse conversion and speed-to-RPS conversion.
3. `bak\car\src\driver\controller\controller\odom_publisher_node.py`
   - `odom_raw`, `set_pose`, `cmd_vel`, velocity limits, covariance constants.
4. `bak\car\src\app\app\lidar_controller.py`
    - LiDAR avoidance/follow/patrol modes, threshold defaults, PID gains, scan angle filtering.
5. `bak\car\src\peripherals\launch\lidar.launch.py`
   - Selects real LiDAR launch files for MS200/LD19 and scan topics.
6. `bak\car\src\driver\controller\launch\rf2o_laser_odometry.launch.py`
   - Provides laser odometry from `/scan_raw` to `/odom_rf2o`.
7. `bak\car\src\peripherals\launch\include\ascamera.launch.py`
   - Provides RGB/depth camera configuration at 640x480/15 FPS.

Use these as reference, not as direct ROS2 dependencies.

Do not assume wheel encoder, DC motor current, bumper, cliff, ultrasonic/ToF, battery percentage, or charging dock support from `bak\car`; those code paths are not present in the audit.

## Recommended production protocol

For the first production-quality version:

1. Use backend-issued mapping sessions for active mapping. The backend returns a compute endpoint and session token; the robot streams high-rate mapping data directly to the compute worker.
2. Use WebSocket with msgpack binary frames for LiDAR, odometry, IMU, and health.
3. Use binary occupancy-grid delta updates for steady-state map changes.
4. Send periodic full compressed map snapshots for resync and correctness.
5. Provide REST map snapshot and PNG fallback for compatibility and diagnostics.
6. Use a cloud/backend camera relay for the first user product version. First implementation closes the loop with backend-relayed MJPEG at 640x480/10fps. WebRTC is not planned for the current roadmap.
7. Use a backend-to-frontend WebSocket for active remote sessions carrying JSON state/pose/task events and binary map payloads.
8. Keep camera separate from high-rate map/state stream so video backpressure does not block pose or safety state.
9. Send pose at a configurable rate, default 5Hz.
10. Development mode can retain LiDAR/pose replay data; product mode does not retain raw streams by default.
11. Every stream frame should include `source_mode`: `real`, `replay`, or `debug`.
12. Production UI should show degraded/unavailable state if live real data is missing, not placeholder data.
13. Ordinary local operation must not require a permanent always-on server connection.
14. Backend proxy streaming can remain only as an explicitly labeled development fallback. The production target is `Robot -> Compute` data plane with `Robot -> Backend` / `Compute -> Backend` control and result reporting.

User viewing path:

1. The first user product version views camera/map/pose through cloud/backend remote sessions.
2. The phone should not need to join the car LAN or car hotspot for the first version.
3. Phone-to-car LAN/hotspot direct viewing can remain a later offline/local-debug fallback.
4. UI must show whether the current stream is cloud/backend, LAN/dev, car-local, replay, or debug.
5. Camera uses backend-relayed MJPEG. WebRTC is not planned for the current roadmap.
6. Map, pose, device state, task trace, stream health, and action results use backend WebSocket.

Later upgrade:

1. More efficient map delta compression and tile caching.
2. Backend-side recording/replay for map debugging and regression tests.
3. Cloud-capable compute sessions require an administrator/device setting, per-session visible notice, and audit logging for data leaving LAN.

## First implementation sequence

1. Define `RobotStreamFrame` envelope:
   - `device_id`
   - `stream`
   - `timestamp`
   - `sequence`
   - `payload`
   - `quality`
2. Extend robot streamer to upload odometry, IMU, health, and optional camera frames.
3. Extend backend receiver to dispatch frames by stream type.
4. Define backend-to-compute mapping job contract and candidate map artifact schema.
5. Make compute mapping consume LiDAR plus pose/session data.
6. Add backend pose/map broadcast using delta plus periodic full snapshot.
7. Add backend-to-car versioned map/pose feedback channel.
8. Add car-side map acceptance/rejection and local cache state.
9. Add robot-vacuum-style autonomous exploration mapping state and car-side localization verification before map activation.
10. Add compute/backend suggested-region generation from real map data after map save.
11. Add confirmed region annotation and simple no-go-zone storage, map-version dependency, and backend-to-car sync.
12. Add temporary obstacle-layer sync and stable-change map update suggestions.
13. Add frontend live map renderer, pose marker, confirmed room/space labels, simple no-go-zone editor, and region correction UI.
14. Add user camera view.
15. Add disconnect/degraded-mode behavior and UI.
16. Add source-mode labeling and reject fake success in production acceptance.

## Backend-to-car authority policy

1. Backend coordinates mapping and provides versioned map/pose feedback; compute worker produces heavy map/model artifacts and stores them through backend-owned object storage.
2. The car owns real-time localization, planning validation, obstacle avoidance, and safety. If compute/backend pose conflicts with local safety/localization, car-side authority wins.
3. Map activation requires compute quality pass, car-side localization/relocalization verification, and user confirmation.
4. The car caches accepted map versions and can continue local safe operation when backend sync is temporarily stale.
5. Backend route/path outputs are suggestions until the car validates them against local state and safety constraints.
6. If backend pose and local pose conflict, the backend raises an alarm and Monitor displays it; the car continues local safe behavior unless local safety checks fail.
7. Monitor provides manual relocalization/debug controls; user frontend does not expose relocalization initially.
8. Compute/backend-suggested room/space regions become car-side navigation targets only after user confirmation, naming, map-version sync, and car-side acceptance.
9. Offline changes are represented as temporary obstacle-layer updates; saved global maps change only after repeated stable evidence and user confirmation.
10. Exploration starts from current/start pose, uses dynamic speed, completes when frontier queue is empty and localization is stable near start, shrinks region on recoverable failure, and treats uncertain hazards as no-go.
11. If compute mapping fails/cancels, the robot falls back to local SLAM/map behavior and continues safe local operation where possible. Compute failure must not leave the robot waiting for a remote decision in ordinary operation.
12. First MVP supports one active map per robot while retaining historical versions.
13. Map versions use `recording`, `candidate`, `verifying`, `accepted`, `active`, `stale`, `rejected`, and `archived` states.
14. Compute jobs use `queued`, `running`, `uploading_artifact`, `succeeded`, `failed`, `cancelled`, and `fallback_local` states.
15. Compute failure does not create a formal user-facing candidate map; activation failure rolls back to the previous active map if available.
16. Map quality gate combines coverage/unknown-area ratio, pose confidence, and car-side local verification.
17. Quality thresholds start as config defaults and become acceptance thresholds after real-car field calibration.
18. Map artifacts use a map bundle manifest with occupancy grid, metadata, quality report, annotations, provenance, and checksum.
19. Compute uploads artifacts through backend-issued signed upload URLs; backend verifies checksum and owns object storage records.
20. Keep only the active map after successful activation; a temporary previous-active rollback window is allowed during activation.
21. Local temporary maps may be promoted only after car-side verification and the normal activation confirmation path.
22. Backend object storage and metadata records own map artifacts; robot caches accepted maps and annotations.
23. Map and compute APIs must carry `task_id`, `session_id`, `trace_id`, and artifact version/checksum where applicable.

## Open questions for the next plan refinement

1. Exact numeric thresholds for map version acceptance, pose correction, stale state, and conflict alarm.
2. Exact room/space region schema and backend segmentation algorithm.
3. Bandwidth constraints on the target LAN and real car hardware.
