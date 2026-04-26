# 11 - Gap Inventory

This file answers the question: what is still not implemented, or implemented but not complete enough?

## Summary

The project already has many working building blocks, but the following areas are not yet production-complete:

1. **Autonomous car loop**: navigation recovery, dynamic obstacles, map quality, and real-world validation.
2. **Semantic task loop**: unified action registry, Plan DSL, confirmation, action result feedback, task trace, and replanning.
3. **Monitor**: existing Monitor is useful, but not yet a complete developer telemetry console with lightweight car-side agent and full workflow/debug graph.
4. **Product backend**: core APIs exist, but real-time telemetry/map/task streams, resource-level RBAC, action capability checks, and result persistence are incomplete.
5. **Mobile frontend**: login/basic pages exist, but map, task timeline, confirmation cards, real-time device state, and voice/action UX are incomplete.
6. **Voice/audio on Windows**: device selection and quality tuning need a stable user-facing configuration and validation flow.
7. **Observability/testing**: missing end-to-end tests and field acceptance records for real car autonomy.
8. **No-mock production readiness**: production acceptance must require real streams, real API results, and real action feedback; replay/debug data may only support diagnosis and regression.

## Robot edge gaps

| Area | Current state | Missing or not polished | Priority |
|---|---|---|---|
| Navigation | A* and DWA exist | Stuck detection, bounded recovery, replan policy, dynamic obstacle input, trace output | P0 |
| DWA local planner | Samples non-negative linear velocity | Cannot choose reverse maneuvers except external recovery; may get trapped in narrow spaces | P0 |
| SLAM | Robot-side 2D occupancy grid works | Production map building should move to backend; robot fallback still lacks loop closure or scan matching | P1 |
| Backend mapping split | Backend has a lightweight `SlamProcessor` prototype | Need production stream contract, map quality, pose output, and frontend renderer | P0 |
| Map lifecycle | Map save/load exists | User-visible map state, stale map detection, map readiness gate before navigation | P1 |
| LiDAR avoidance | Reactive avoidance/follow/patrol exists | Not unified with navigation as dynamic constraints; no trajectory-level prediction | P1 |
| Perception fusion | LiDAR/vision/tracking fusion skeleton exists | Vision-to-world uses approximate object size/depth; not full EKF; not validated end to end | P1 |
| Controller | Ackermann and calibration exist | Servo feedback loop, surface profiles, current-vs-target state, motion accuracy validation | P1 |
| Debug runtime | 2D/debug runtime exists | It must be treated as Monitor/debug tooling only, not production acceptance | P2 |
| Teleop/gamepad | Windows pygame and Linux inputs exist | Hotplug/dropout tests, per-controller profile UX, real-car command routing trace | P1 |
| Safety | Stop events exist | Global command arbitration across teleop/navigation/semantic/workflow/backend commands needs explicit policy | P0 |
| Source-mode separation | Debug/replay flows exist | Need strict `real`/`replay`/`debug` labeling so fake data cannot be mistaken for live car capability | P0 |

## Robot modules that are present but need stronger completion criteria

| Module | Gap |
|---|---|
| `navigation` | Must fail safe when no path exists; must publish reason and recovery attempts. |
| `slam` | Must publish map readiness/quality and drift warnings before being used by navigation. |
| `perception_fusion` | Must provide calibrated camera parameters and verified dynamic obstacle output. |
| `controller` | Must expose enough state for feedback, diagnostics, and calibration verification. |
| `simulation_runtime` | Re-scope as Monitor/debug-only tooling; cannot be used as acceptance evidence. |
| `teleop` | Must persist mapping changes, apply them immediately, and show real-car command routing clearly. |
| `llm_agent` | Should stop owning planning/execution/action schema; become compatibility/entry layer. |
| `ws_streamer` and `mqtt_client` | Need normalized stream contracts and reconnect/error visibility in Monitor/backend. |

## Semantic planning gaps

| Capability | Current state | Missing |
|---|---|---|
| Fuzzy instruction decomposition | Split across robot `llm_agent`, backend conversation, and text2action prototype | Unified Plan DSL and action schema |
| Fast local commands | Keyword matcher exists | Unified with Action Registry and trace output |
| Complex planning | Backend LLM function calling exists | Shared action schema, plan validation, repair, confirmation, execution feedback |
| Confirmation | Not systematically action-risk driven | `risk_level` policy, mobile confirmation cards, timeout-cancel behavior |
| Execution trace | Some workflow/event state exists | Dify-like task graph with step status, observations, watcher, retry, abort, replan |
| Replanning | Not a first-class semantic feature | Watcher-triggered replan and user-visible reason |
| Result feedback | Robot and backend results are not unified | Correlated `action_id`, `task_id`, `step_id`, final status and error reason |

## Monitor gaps

| Area | Missing or not polished |
|---|---|
| Deployment split | Need lightweight car telemetry/debug agent plus developer-machine Monitor console. |
| Event view | Needs normalized event aliases, correlation IDs, severity, and exportable trace. |
| State view | Needs categorized StateStore diff, update rate, search, and historical snapshots. |
| HAL view | Needs device-specific diagnostics for motor, camera, mic, speaker, LiDAR, and gamepad. |
| Debug tools | Need clearer source-mode status, map/obstacle/path overlays, and command routing visibility. |
| Workflow/semantic graph | Needs Plan/Step/Observation/Watcher graph, retries, replans, and failure points. |
| Semantic debug input | Needs manual fuzzy-command input that uses the real planner/registry/executor path, not a fake demo response. |
| Config | Needs safe editable fields, restart-required markers, and risk gating. |
| Diagnostics | Needs one-click diagnostic package export. |

## Product backend gaps

Evidence from `backend\control\router.py`: control currently checks device exists/online, then builds from a small `builder_map` of actions. It does not yet enforce device ownership, capability checks, risk policy, or action-result feedback.

| Area | Current state | Missing |
|---|---|---|
| Control API | `move`, `stop`, `set_led`, `play_sound`, mapping, calibrate | Navigation goals, mode changes, semantic task actions, capability checks, registry-driven validation |
| RBAC | JWT and roles exist | Resource-level device/class/task/map ownership checks |
| Action feedback | MQTT send result only | Robot accepted/running/succeeded/failed/rejected/timeout feedback persisted to task |
| Telemetry | Query/on-demand paths exist | Unified real-time push stream and frontend state store |
| Map | Storage/export exists | Real-time map update stream, frontend renderer integration |
| Camera | HAL/frontends have pieces | Product backend and user frontend lack a first-class live camera stream contract |
| Conversation | REST chat exists | Robust mobile WebSocket/task stream, confirmation, action cards, trace |
| Analytics | Basic stats exist | Rollups, trends, anomaly/health summaries |
| Audit log | Partial/admin logs exist | Log all control, permission, map reset, config, and dangerous actions |
| No fake success | Some routes only confirm command send | Production task success must require robot acknowledgement/action result, not only backend send success |
| Vague placeholder responses | Some future features risk UI-only/hardcoded success | Need explicit unavailable/degraded/failed states until real implementation exists |

## Mobile frontend gaps

Evidence from current pages:

1. `frontend\src\pages\map\map.vue` starts/stops mapping and previews saved map images, but does not render a live occupancy grid, pose, route, navigation goal, or obstacle layers.
2. `frontend\src\pages\conversation\conversation.vue` sends REST chat and shows simple action buttons, but lacks a real task stream, confirmation cards, step timeline, and robust action feedback.
3. `frontend\src\pages\devices\detail.vue` shows telemetry cards and Monitor WebSocket data, but does not provide product-grade device telemetry stream, map section, sensor charts, or capability-aware controls.
4. Admin/teacher pages have useful forms and summaries, but still need richer charts, task builders, progress views, and permission-aware UX.

| Page | Missing |
|---|---|
| Home/index | Device status, current task, quick actions, alerts, map preview |
| Devices | Device binding/creation, sharing, permission label, real-time state |
| Device detail | Sensor charts, map preview, capability-aware controls, task status |
| Conversation | Task timeline, confirmation cards, voice confidence, action result feedback |
| Map | Canvas/grid renderer, robot pose, path, goal selection, obstacle/no-go zones |
| Camera | Direct live camera view with connection state and mobile-compatible protocol |
| Fitness | Real-time session binding to robot pose/exercise events, pose visualization, achievement trigger |
| Admin | Real charts, audit log filters, device/user permission management |
| Teacher | Class roster, task assignment builder polish, live student progress |

## Windows development gaps

| Area | Missing or not polished |
|---|---|
| Audio output quality | Need device/sample-rate/channel selection, resampling policy, and test audio page. |
| ASR/wakeup/TTS device selection | Need unified UI/config for mic/speaker/model/provider selection on Windows. |
| Gamepad | ROG/Xbox/PS profiles need visible detection, mapping persistence, and test screen. |
| Debug tooling | Needs a clearly labeled development loop for protocol/UI debugging, not acceptance. |
| Mock/replay labeling | Need clear UI/API labels when data is replay/debug, never silently shown as real car data. |

## Documentation gaps

1. Need user-facing docs separate from Monitor/developer docs.
2. Need deployment docs for:
   - Windows development with real backend and debug tools
   - car edge runtime
   - product backend/frontend
   - developer Monitor console
3. Need API docs for action registry, task trace, telemetry stream, map stream, and RBAC.
4. Need field test checklist and known limitations.
5. Need diagrams for target architecture, data flow, semantic planning, Monitor telemetry, and deployment.

## What should be considered "done"

The project should not be called complete until:

1. A user can issue a fuzzy text/voice command and see a validated plan, confirmation if needed, execution progress, and final result.
2. The robot uploads LiDAR/odometry/IMU/camera/state data, backend builds the map, and user frontend sees map, current pose, and live camera.
3. The robot can navigate to a goal, handle obstacles locally, recover or abort safely, and show the reason.
4. Monitor can show the full debug chain from input to EventBus to module state to action result.
5. Product backend enforces resource-level permissions and persists task/action results.
6. Mobile frontend renders real-time device state, map, pose, camera, task timeline, and confirmation cards.
7. Real-car validation proves the full loop before production acceptance.
8. Field tests document pass/fail for motion, stop, mapping, navigation, obstacle handling, voice/text task execution, camera, and disconnect safety.
9. No production acceptance depends on mock data, fake devices, placeholder camera frames, fake maps, fake telemetry, or fake action results.
10. Monitor semantic debugging proves the real command-to-plan-to-action-result chain, with execution gated by operator confirmation.
