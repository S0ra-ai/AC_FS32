# 07 - Product Backend and RBAC

## Product backend role

The product backend is not the robot runtime and should not be the heavy mapping worker. It manages users, devices, permissions, conversations, task records, telemetry, map metadata, compute-job coordination, and backend semantic planning support. The robot must be able to run almost offline with cached map/config/capability data and a local text2action route for common commands. Backend connectivity is required only for backend-dependent features such as map/compute sessions, remote viewing/control sessions, sync, and complex/cloud planning.

Deployment and connectivity assumptions:

1. Robot edge runs as systemd/script-managed services.
2. Backend, compute worker, and frontend are containerized.
3. Robot networking is outbound-only to backend/cloud/compute. Do not require public inbound access to the car.
4. Updates use signed manifest plus administrator-triggered manual apply for the first production-ready version.
5. Backend APIs and streams must carry trace IDs and source-mode labels for acceptance and debugging.

Data ownership:

1. Backend is canonical for task records, plans, trace records, user confirmations, and task history.
2. Robot emits action results and observations.
3. Robot is authoritative for real-time device state, safety state, pose source, module state, and hardware state; backend caches state with stale/degraded markers.
4. Backend brokers camera sessions, permissions, and audit logs. Video recording is not enabled in MVP.
5. API/schema source uses OpenAPI plus JSON Schema and the shared Action Registry.
6. `task_id`, `action_id`, `session_id`, and `trace_id` are required for end-to-end correlation.

## Critical gaps

1. Real-time telemetry push is incomplete.
2. Conversation WebSocket/token path needs completion for mobile clients.
3. Backend map building exists only as a lightweight occupancy-grid prototype; the target needs a separate compute-worker contract and map updates are not fully pushed/rendered.
4. Device control supports only a small action set and lacks capability pre-checks.
5. Resource-level RBAC is missing or incomplete.
6. Action execution feedback from robot to backend is not unified.
7. Live camera/video stream is not yet part of the product backend contract.

## Required backend capabilities

### Device access model

1. Administrator can bind, configure, share, delete, and control family devices.
2. Family member can use shared devices according to granted permissions.
3. Guest is not included in the first MVP; guest support is later work.
4. Every device/task/map query must check resource ownership, family membership, or sharing permission.
5. APIs and data structures should support multi-user and multi-device from the start, even if the first mobile UI focuses on one selected device.

### Task API

Recommended endpoints:

```text
POST /api/conversation/chat
GET  /api/tasks/{task_id}
GET  /api/tasks/{task_id}/stream
GET  /api/tasks/{task_id}/debug-stream
POST /api/tasks/{task_id}/confirm
POST /api/tasks/{task_id}/abort
POST /api/tasks/{task_id}/debug/run
POST /api/tasks/{task_id}/debug/step
GET  /api/devices/{device_id}/state
GET  /api/devices/{device_id}/map
GET  /api/devices/{device_id}/telemetry/stream
```

### Control authority

1. Cloud/mobile web may start task-level commands, including motion tasks, only after required confirmation.
2. Continuous manual teleoperation is not a cloud-first feature. It requires the controller/client to be on the same network as the car.
3. Same-network manual teleoperation is available to administrators and explicitly granted family members.
4. Same-network manual teleoperation uses a 2 second heartbeat timeout; lost heartbeat must stop the robot safely.
5. Voice control is hybrid: local hotwords/common commands first, cloud/backend planning for complex commands.
6. Monitor and physical gamepad are debugging/development tools, not ordinary product controls.

### Action feedback loop

1. Backend creates `task_id`, `step_id`, and `action_id`.
2. Backend planner creates candidate plans when the instruction is ambiguous.
3. User selects/confirms the candidate plan when required.
4. Backend sends command to robot with action ID and correlation ID.
5. Robot validates capability, state, map/localization, risk, and safety before accepting.
6. Robot publishes accepted/rejected/running/succeeded/failed/unavailable/unsupported.
7. Backend persists result.
8. Frontend receives a simplified task stream; Monitor receives the full debug stream.

### Real-time streams

Streams needed:

1. device online/offline
2. telemetry
3. backend/compute map updates
4. corrected/current pose
5. live camera stream metadata/control
6. task trace
7. action results
8. alerts/errors

### Backend mapping and compute service

The first architecture target is backend-coordinated map building with car-side real-time control retained. The backend owns product/session/map metadata; compute worker owns heavy map/model generation.

Robot uploads:

1. LiDAR scan
2. command odometry and RF2O/scan-matching pose when available
3. IMU
4. camera JPEG/H264 stream or sampled frames
5. selected depth/detection results
6. gamepad/control events
7. voice transcript when relevant
8. robot state/health

Backend/compute outputs:

1. occupancy grid/map snapshots or deltas
2. map metadata and quality status
3. current/corrected pose for user frontend
4. stream health and latency
5. saved map records
6. versioned backend map/pose feedback for car-side local navigation/local map use
7. suggested room/space regions generated from real map data, pending user confirmation
8. compute job progress, artifact checksum/provenance, and degraded/unavailable states

Car-side fallback:

1. If backend map building is required but no usable map is cached, map-dependent autonomous tasks are unavailable.
2. If a usable map/config/space annotation set is cached, the car continues local safe operation and reports backend stale/degraded state.
3. Local stop, pause, manual safe control, and safety arbitration remain available.
4. Remote viewing/control and backend planning are unavailable or degraded when the backend link is absent.
5. The user frontend and Monitor must show the degraded/offline-sync state.

Compute worker boundary:

1. Compute consumes real robot session data or backend-captured session logs.
2. Compute returns candidate map artifacts, pose products, room/space/no-go suggestions, quality reports, and failure reasons.
3. Compute never directly commands robot motors or bypasses robot-side validation.
4. Direct robot-to-compute streams use backend-issued session tokens and WebSocket+msgpack frames so high-rate data does not bottleneck product APIs.
5. Backend proxy streaming is development fallback only and must be labeled as such.
6. Cloud compute/upload is allowed only after administrator/device setting authorization, visible per-session notice, and audit logging.
7. Backend object storage owns map artifacts and metadata; compute worker is an artifact producer, not a product-data owner.

### Production stream protocol target

Production connections should be session-based or sync-based. Do not require a permanent always-on server connection for ordinary local robot operation.

Map stream:

1. Use binary occupancy-grid delta updates during active mapping/sync sessions for steady-state bandwidth.
2. Send periodic full compressed snapshots for resync.
3. Provide REST snapshot and PNG fallback for compatibility, diagnostics, and slow clients.
4. Include map version, sequence, origin, resolution, width, height, dirty region, and checksum.

Pose stream:

1. Configurable frequency, default 5Hz during active viewing/mapping sessions.
2. Include source, covariance/quality, timestamp, map version, and stale/degraded flags.
3. Backend pose corrections are advisory/bounded inputs to car-side localization, not direct real-time control commands.

Map feedback:

1. Every map update has a version, timestamp, checksum, origin, resolution, and quality score.
2. The car accepts or rejects map versions locally.
3. The car performs final path validation and local avoidance with its cached map.
4. Backend may provide global route suggestions, but the car validates them before execution.
5. If backend and local pose diverge, backend raises an alarm and Monitor displays the conflict; car-side local safety remains authoritative.

Space/room annotations:

1. Compute/backend may suggest connected space/room regions from real occupancy-grid data.
2. Suggested regions are not executable navigation targets until a user confirms and names them.
3. Confirmed regions support preset names plus custom names and can represent irregular polygons/masks.
4. The backend stores confirmed region annotations with map version, checksum, geometry, name, and revision.
5. The car caches confirmed region annotations with the accepted map version and uses them for local navigation target resolution.
6. If the car rejects the map version, it must also reject dependent region annotations.
7. User-facing APIs must distinguish `suggested`, `confirmed`, `stale`, and `rejected` region states.

Camera stream:

1. MVP uses MJPEG over HTTP with authentication and device access checks.
2. Target 640x480 at 10fps by default.
3. WebRTC is not planned for the current roadmap.
4. Keep camera transport separate from map/pose stream so video backpressure does not block state updates.

Retention:

1. Development mode may save LiDAR/pose replay data.
2. Product mode does not save raw streams by default.
3. Camera/video is not stored by default unless an explicit recording feature is added with permission and retention policy.
4. Development raw retention is allowed only when explicitly labeled as development/replay data.
5. Cloud upload is controlled by administrator/device setting plus visible per-session notice and audit logging.

## RBAC implementation plan

1. Add device ownership/sharing table if missing.
2. Centralize resource checks in backend auth helpers.
3. Apply checks to device, control, conversation, map, telemetry, fitness, teacher/admin APIs.
4. Add audit logs for sensitive actions:
   - control command
   - emergency stop
   - permission grant/revoke
   - map delete/reset
   - config update
5. Add tests for cross-user access denial.

## Action schema unification

Backend should not maintain a separate hardcoded `AVAILABLE_ACTIONS` list long term.

1. Load or sync the same Action Registry schema used by robot edge.
2. Use action schema for backend planner prompt rendering.
3. Use action schema for parameter validation and capability pre-checks.
4. Show action metadata to frontend for confirmation cards.
5. Include unsupported/unavailable action states with explicit reasons.
6. In the first version, backend owns fuzzy planning; robot edge owns safety/capability acceptance and execution.
7. User frontend shows only simplified task state; Monitor shows the full plan/action/debug chain.

Implementation progress:

1. Backend now loads the repository-local shared `config/action_registry.json` through `backend/shared_action_registry.py`.
2. Backend conversation planning generates LLM tool schemas from the shared registry instead of a separate hardcoded action list.
3. Backend conversation and control paths normalize legacy aliases such as `forward`, `stop`, and `set_led` to product-level ops such as `move.forward`, `move.stop`, and `peripheral.led`.
4. `/api/control/actions` exposes backend-visible public actions from the shared registry for frontend/diagnostic use.
5. Conversation command results are persisted to `action_result_records` as channel acceptance/rejection/failure records. `accepted` means the backend sent the command to the robot channel; it is not treated as robot execution success.

### Semantic planning service

First version:

1. Robot edge performs offline parsing for common/local commands through text2action IntentRouter and optional MiniPlanner.
2. Backend performs complex semantic planning, ambiguous candidate generation, heavy repair, and remote planning.
3. Ambiguous instructions return candidate plans instead of executing silently.
4. User selects a candidate plan or answers a clarification before execution.
5. Plans can cover existing modules broadly, but every action must be backed by a real registered capability.
6. If a module capability is not implemented, unavailable, disabled, or unsupported on the current platform, the backend and robot return that status and reason.
7. Robot-side validation can reject unsafe or unsupported actions even if the backend planned them.
8. Motion-action failure triggers robot safe stop first, then user decision; low-risk actions may retry according to registry policy.

## First implementation order

1. Define streaming envelopes for LiDAR, odometry, IMU, camera, pose, map, map delta, map snapshot, and health.
2. Fix conversation WebSocket/mobile token behavior.
3. Add real-time telemetry and pose broadcast.
4. Add backend map update broadcast and versioned car feedback.
5. Add local map acceptance/rejection result reporting from car to backend.
6. Add backend suggested-region generation and confirmed region annotation APIs.
7. Add car-side region annotation cache with map-version dependency.
8. Add live camera stream endpoint/control.
9. Add action result feedback persistence.
10. Add resource-level device access checks.
11. Unify backend planner actions with robot Action Registry.
12. Add candidate-plan APIs and Monitor workflow debugger endpoints.
