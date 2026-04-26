# 16 - Compute Mapping Topology

## Question

The proposed system has these deployable surfaces:

1. Robot edge / car side
2. Mobile user frontend
3. Product backend
4. Compute side for mapping/modeling
5. Developer Monitor

This document refines their boundaries and compares the design with robot-vacuum mapping architectures.

## Robot-vacuum reference model

Most mature robot-vacuum systems use a hybrid model:

1. Real-time SLAM/localization/path planning runs locally on the robot.
2. The robot stores an accepted map locally so normal operation continues offline.
3. Cloud/backend/app sync is used for multi-user access, map backup, room naming, no-go zones, history, remote viewing/control, and heavier post-processing.
4. User app edits are synced back to the robot and become executable only after the robot accepts the map/config version.

The key lesson: cloud/backend/compute improves map quality and user experience, but the robot must not depend on network latency for immediate obstacle response or safety.

## Recommended AC_FS32 model

Use a hybrid edge-first architecture:

```text
Mobile frontend
  -> Product backend
       - auth/RBAC
       - device/task/map records
       - stream/session coordination
       - job queue for compute side
       - task/action trace
       - map/product API

Robot edge
  -> local safety, HAL, control, localization, obstacle avoidance
  -> local temporary map/obstacle layer
  -> cached accepted map/config/space annotations
  -> sensor/pose/map-session uplink when mapping/sync session is active

Compute side
  -> consumes real sensor/session data
  -> builds/enhances map/model
  -> produces versioned map products, pose corrections, quality reports, room/space suggestions
  -> never directly controls motors

Monitor
  -> direct local debug first
  -> full trace/log/state/HAL/map diagnostics
```

## Backend versus compute side

The backend should be a control plane and product state owner. The compute side should be the heavy worker.

| Responsibility | Product backend | Compute side |
|---|---|---|
| Users/devices/RBAC | Owns | No |
| Task records/action trace | Owns | Emits job progress/results |
| Map metadata/version records | Owns | Produces candidate map artifacts |
| Sensor stream session auth | Owns | Uses granted session/token |
| High-rate SLAM/map building | Coordinates | Owns |
| Room/space suggestion generation | Stores/serves | Produces suggestions |
| Camera/live viewing metadata | Owns | Optional perception only |
| Real-time robot safety/control | No | No |
| Direct motor command | No | Never |

## Data-plane options

### Option A - Backend proxies all data to compute

```text
Robot -> Backend -> Compute -> Backend -> Robot/User
```

Pros:

1. Simple security model.
2. One robot connection target.
3. Easier logging and replay capture.

Cons:

1. Backend becomes high-bandwidth bottleneck.
2. Video/LiDAR/map streams can compete with API latency.
3. Scaling requires backend stream infrastructure.

Best for early LAN development and low stream rates.

### Option B - Backend coordinates, robot streams directly to compute

```text
Robot -> Backend: create mapping session
Backend -> Robot: compute endpoint + session token
Robot -> Compute: high-rate LiDAR/pose/camera data
Compute -> Backend: map artifacts/progress/quality
Backend -> Robot/User: accepted map metadata and product streams
```

Pros:

1. Better bandwidth and latency.
2. Backend remains product/control plane.
3. Compute can scale independently.

Cons:

1. More complex networking and token/session handling.
2. Need fallback when direct compute is unreachable.
3. Harder for NAT/public-network cases unless tunneling is added.

Best long-term architecture.

### Option C - Robot builds local map first, compute enhances later

```text
Robot local SLAM -> accepted local map
Robot/backend sync sensor logs/map snapshot -> Compute post-process
Compute returns enhanced map/regions -> user/car confirm
```

Pros:

1. Closest to robot-vacuum offline model.
2. Robot remains useful without compute side.
3. Strongest safety/offline story.

Cons:

1. Requires enough robot compute for baseline local SLAM.
2. Enhanced map may lag behind live exploration.
3. More complicated map merge/versioning.

Best for production reliability if the robot can handle baseline local mapping.

## Confirmed decisions

1. Data path: use backend-issued session tokens and direct robot-to-compute streaming for high-rate mapping data.
2. Robot local SLAM policy: keep a baseline local SLAM/localization capability on the car. Compute enhances maps but must not be required for basic cached-map safety/navigation.
3. Compute deployment: run compute side as a separate service/container, even in the first real implementation.
4. First mapping/modeling scope: 2D occupancy map, pose/quality products, room/space segmentation, and no-go metadata. 3D modeling is later work.
5. Data boundary: first user viewing path is cloud/backend remote viewing, not phone LAN/hotspot. Cloud upload/remote viewing must be authorized by administrator/device setting and visible per session.
6. Robot-to-compute protocol: WebSocket with msgpack binary frames.
7. Artifact storage: backend-owned object storage and map metadata records. Compute returns artifacts/results, not independent product ownership.
8. Cloud consent policy: administrator/device setting controls whether cloud upload is allowed, and each active cloud session still shows a clear notice.
9. Pose/map conflict policy: car-side local SLAM, safety, and validation are authoritative. Compute outputs become pending/rejected/degraded when they conflict.
10. Room/space segmentation policy: compute auto-suggests rooms/spaces from real 2D map data; user confirmation is required before they become executable navigation targets.
11. Map activation gate: ordinary user flow is strict, while Monitor can perform an explicit engineering override with audit trail.
12. Compute failure policy: if compute mapping fails or is cancelled, end the compute session and keep local robot safety/local temporary mapping state instead of blocking the robot.
13. Mobile map editing scope: first version supports user confirmation/naming plus simple brush/no-go editing, not advanced CAD-like editing.
14. Raw sensor retention: raw LiDAR/pose/camera retention is development-only by default. Product mode stores map products and metadata unless a separate consented recording feature is added.
15. Multi-device scope: backend schema/API should be multi-device ready, while the first mobile UI can focus on one selected device.
16. Map quality preset: balanced product thresholds by default.
17. Compute fallback: compute is not a real-time dependency. If compute fails/cancels, switch back to local robot-vacuum-style behavior using local SLAM/map state and keep safe local operation.
18. Mapping bandwidth preset: LAN standard for robot-to-compute when they are on the same network; cloud viewing uses backend/cloud relay policy instead of requiring the phone to join LAN.
19. Monitor override scope: developer/debug mode only, not an ordinary user feature.
20. Phone/user connection: first MVP is cloud/backend viewing. Phone-to-car hotspot/LAN direct viewing is not required for the first user product version and can remain a later/local-debug fallback.
21. Cloud video transport: backend-relayed MJPEG at 640x480/10fps. WebRTC is not planned for the current roadmap.
22. Cloud state stream: backend WebSocket carries map, pose, task trace, device state, stream health, and action results to the mobile frontend.
23. Ordinary user MVP requires cloud/backend viewing. LAN/hotspot direct connection must not be a prerequisite for user-facing features.
24. Map versions use the full state machine: `recording -> candidate -> verifying -> accepted -> active -> stale/rejected/archived`.
25. Map activation requires compute quality pass, car-side local relocalization/verification pass, and user confirmation.
26. First MVP supports one active map per robot while retaining historical versions.
27. Compute jobs use standard states: `queued`, `running`, `uploading_artifact`, `succeeded`, `failed`, `cancelled`, and `fallback_local`.
28. Compute failure does not create a formal user-facing candidate map. The robot keeps local temporary/cache behavior only.
29. New map activation failure automatically rolls back to the previous active map if one exists.
30. Map quality gate combines coverage/unknown-area ratio, pose confidence, and car-side local verification.
31. Quality thresholds start as config defaults and become acceptance thresholds after real-car field calibration.
32. Map artifacts use a map bundle manifest: occupancy grid, metadata, quality report, annotations, provenance, and checksum.
33. Compute uploads artifacts through backend-issued signed upload URLs; backend verifies checksum and owns object storage records.
34. Keep only the active map after successful activation; a temporary previous-active rollback window is allowed during activation.
35. Local temporary maps may be promoted only after car-side verification and the normal activation confirmation path.

## Implementation progress

1. Backend now persists `mapping_sessions`, `compute_mapping_jobs`, and `map_artifacts` for the first real robot/backend/compute contract.
2. `POST /api/maps/{device_id}/sessions` creates a backend-coordinated mapping session, returns a msgpack stream contract, and starts robot mapping through the shared control channel.
3. Compute workers can report progress and candidate artifacts, but artifacts remain candidates until quality, robot verification, and user confirmation pass.
4. Backend stream receiver accepts `RobotStreamFrame` envelopes and rejects mismatched device IDs or invalid source modes instead of silently processing ambiguous frames.
5. Mobile map page now starts mapping through the session contract and shows session/job state.
6. Backend camera relay now serves the cloud/backend remote-viewing MVP from real `camera_frame` stream data and returns unavailable when no fresh frame exists.
7. Candidate map activation now has an explicit backend gate: quality pass, robot verification, user confirmation, admin-only engineering override, and single active artifact per device.
8. Backend now exposes list endpoints for mapping sessions, compute jobs, and map artifacts so Monitor/admin surfaces can inspect compute progress and activation state.
9. Backend now records compute-produced room/space region suggestions per map artifact and requires both user confirmation and robot acceptance before a suggestion becomes a confirmed navigation annotation.

## Recommended combined approach

Use a staged hybrid:

1. First real implementation: Option B with backend-issued session token and direct robot-to-compute stream.
2. Debug fallback: backend proxy streaming may remain as an explicitly labeled development fallback, not as the production target.
3. Offline reliability: Option C principles still apply. The robot keeps baseline local SLAM/localization, caches accepted maps, and keeps local safety/navigation working even when backend/compute is stale or unavailable.

In practice:

```text
Robot edge
  - always: local safety, obstacle avoidance, command odom, IMU/LiDAR pose confidence, emergency stop
  - active mapping session: stream sensor/pose frames
  - after map acceptance: cache map + annotations locally

Backend
  - creates mapping session
  - grants stream token/compute target
  - owns object storage for candidate/accepted map artifacts
  - stores task/map/job metadata
  - serves mobile frontend
  - receives compute artifacts and robot acceptance/rejection

Compute side
  - builds occupancy grid / pose graph / map quality
  - suggests rooms/spaces/no-go candidates
  - returns versioned candidate map products
  - runs as an independent service/container

User frontend
  - sees live camera/map/pose/task state
  - confirms save/activation/room naming/no-go zones

Monitor
  - sees raw streams, map quality, pose conflicts, compute job logs, source modes
```

## What the robot should upload

Do not upload only "the map" if compute is expected to build the map. Upload a session stream:

1. LiDAR scans
2. command odometry
3. LiDAR odometry / scan-matching pose when available
4. IMU
5. timestamped robot state and battery
6. camera RGB/depth frames or sampled keyframes when enabled
7. local map deltas or snapshots if local SLAM is enabled
8. control/source-mode events for traceability

## What compute should return

1. `candidate_map_version`
2. occupancy grid snapshot/delta
3. map quality score and failure reasons
4. pose graph or corrected pose stream, advisory only
5. room/space suggestions
6. frontier/exploration status where applicable
7. no-go/hazard candidates
8. artifact checksum and provenance

First version returns 2D map products only. Camera semantic overlays and 3D modeling are later upgrades unless explicitly re-scoped.

## Authority policy

1. Compute products are candidate products.
2. Backend stores and serves product metadata.
3. Robot accepts or rejects map versions locally.
4. User confirms map activation and room/space labels. Monitor-only override can activate a lower-confidence map for engineering validation with explicit audit.
5. Robot safety/local obstacle avoidance always wins over backend/compute suggestions.
6. Compute and backend must never directly command motors.
7. If compute/backend is unavailable:
   - stop active compute-dependent mapping session cleanly;
   - fall back to local SLAM/map behavior like a robot vacuum;
   - keep local safe operation on cached accepted map or local temporary map if available;
   - show stale/degraded state in user frontend and Monitor.

## Naming recommendation

Use these deployment names:

| Name | Meaning |
|---|---|
| Robot Edge | Code running on the car |
| Product Backend | Auth, users, devices, maps, tasks, stream/session control |
| Compute Worker | Heavy mapping/modeling/perception job runtime |
| Mobile Frontend | Ordinary user phone pages |
| Monitor Console | Developer/operator diagnostics and debugging |

Avoid calling the compute side "backend" because it will blur ownership. The backend owns product state; compute workers produce artifacts.

## Open decisions

1. Exact numeric map quality thresholds for activation, warning, degraded state, and rejection after real-car field calibration.
2. Exact compute failure reason taxonomy and local fallback state names.
3. Exact device-level cloud consent UI copy, audit fields, and revocation behavior.
