# 03 - Target Architecture

## Layer split

```text
User Frontend (mobile-first)
  - device selection
  - voice/text commands
  - task timeline
  - map and status
  - confirmation cards

Product Backend
  - users/devices/RBAC
  - conversation and task records
  - backend semantic planner
  - map/task metadata and stream/session coordination
  - compute-worker job dispatch for heavy mapping/modeling
  - session-based/sync-based bridge to robots

Compute Worker
  - high-rate mapping/modeling jobs
  - map quality and pose-correction products
  - room/space/no-go suggestions
  - artifact checksums and provenance
  - never directly controls motors

Robot Edge Runtime
  - HAL and hardware safety
  - controller/localization/navigation/obstacle avoidance/perception
  - raw/semiraw sensor uplink for backend mapping
  - local cached map/config/space annotations for offline operation
  - local text2action IntentRouter/MiniPlanner for offline commands
  - governed event runtime with command/result/observation trace
  - plan validation and execution
  - lightweight telemetry/debug agent

Developer Monitor Console
  - full event/state/log/module/HAL views
  - real-device gamepad diagnostics and clearly labeled debug tools
  - semantic plan/workflow debugging
  - trace export and controlled debug commands
```

## Robot edge runtime responsibilities

1. Own the safety boundary.
2. Keep real-time localization, navigation, obstacle avoidance, hardware control, and emergency safety local.
3. Validate every action against platform capability, hardware state, parameter limits, risk level, and current mode.
4. Execute only through EventBus-governed adapters, PlanExecutor/WorkflowEngine compatibility adapters, and existing submodules.
5. Upload LiDAR, odometry/encoder, IMU, camera, selected perception results, control events, voice transcript, and health data to the backend according to stream policy.
6. Cache accepted backend map versions locally and use them for local navigation/planning.
7. Publish normalized observations and action results.
8. When backend is unavailable after a usable map/config is cached, continue local navigation, avoidance, voice/device logic, and safety where possible with stale/degraded indicators.
9. Treat backend mapping, cloud planning, remote viewing, and remote control as optional sessions, not permanent runtime dependencies.
10. Keep a local text2action route for stop/pause/return/simple named-space commands and optional MiniPlanner-based offline planning where model resources allow.

## Product backend responsibilities

1. Authenticate users and authorize device/task/map access.
2. Own map metadata, session coordination, and compute-worker job dispatch while returning map versions, pose corrections, and status streams.
3. Persist conversations, tasks, plans, step results, telemetry summaries, camera stream metadata, and map metadata.
4. Provide backend semantic planning for complex, ambiguous, remote, or heavy tasks; robot edge still validates and executes or rejects.
5. Relay commands to robot edge with action IDs and correlation IDs.
6. Receive robot action results and expose them to user frontend and Monitor.
7. Do not act as the real-time safety/control loop.
8. Support multi-user and multi-device ownership for family-oriented roles.

## Compute worker responsibilities

1. Consume real mapping-session data from robot streams or backend-captured session logs.
2. Build or enhance maps, pose products, quality reports, and room/space suggestions.
3. Return candidate artifacts to the backend with version, checksum, source-mode, and provenance metadata.
4. Never directly command robot hardware.
5. Scale independently from the product backend.
6. Be optional for ordinary cached-map operation; compute unavailability should degrade mapping/enhancement sessions, not local safety.

## User frontend responsibilities

1. Hide engineering internals.
2. Show understandable task progress and robot state.
3. Ask for confirmation when actions are risky, ambiguous, or require user context.
4. Provide product-level stop, pause, cancel, and return-style controls where supported.
5. Display live camera, maps, routes, current pose, and relevant safety warnings.

## Developer Monitor responsibilities

1. Show raw and normalized system internals.
2. Support event/state/log filtering, module status, HAL diagnostics, and config inspection.
3. Visualize semantic planning as a workflow graph with Plan, Step, Observation, Watcher, retries, and replans.
4. Support real-device gamepad mapping, clearly labeled debug/replay views, and controlled command injection.
5. Connect directly to the car-side Monitor service for现场调试 first; backend proxy/tunnel is a later remote-debug option.
6. Run heavy UI, history, and aggregation on the developer machine where possible.

## Data contracts

### Event envelope

```json
{
  "event_id": "uuid",
  "event_type": "NavigationStateChangedEvent",
  "domain": "navigation",
  "source": "navigation",
  "source_mode": "real|replay|debug|sim",
  "timestamp": 0.0,
  "trace_id": "task-or-session-trace",
  "correlation_id": "action-or-step-id",
  "causation_id": "event-that-caused-this",
  "priority": "critical|high|normal|low",
  "risk_level": "safe|needs_confirm|dangerous|disabled",
  "visibility": "monitor|user|backend|internal",
  "payload": {}
}
```

Implementation choices:

1. `core` owns envelope/trace helpers but does not absorb all slow-path dispatch logic.
2. A separate event-runtime wrapper/module manages slow queues, trace bridge, queue metrics, and handler diagnostics.
3. Synchronous handlers warn at 50 ms.
4. Critical safety events execute synchronously first and mirror to high-priority trace.
5. Legacy events are normalized by adapters; new normalized events require metadata.
6. Live trace uses JSON WebSocket; high-rate mapping/compute streams stay separate.

### Action request

```json
{
  "action_id": "uuid",
  "op": "move.drive",
  "params": {"linear": 0.2, "angular": 0.0},
  "source": "user_frontend|monitor|voice|workflow",
  "risk_level": "safe|needs_confirm|dangerous|disabled",
  "correlation_id": "task-or-step-id"
}
```

### Action result

```json
{
  "action_id": "uuid",
  "status": "accepted|running|succeeded|failed|rejected|timeout|aborted",
  "message": "human readable summary",
  "observation": {},
  "timestamp": 0.0
}
```

### Task trace event

```json
{
  "task_id": "uuid",
  "step_id": "step-1",
  "type": "plan_ready|step_start|observation|watcher_triggered|step_done|plan_failed",
  "payload": {},
  "visible_to_user": true
}
```
