# 09 - Refactor Roadmap

## Refactor rule

Avoid a big-bang rewrite. Every refactor must preserve the current event-driven runtime and have tests plus real-car validation for production-critical paths.

## No-mock production rule

1. Do not implement production features with mock data, fake devices, fake maps, fake camera frames, fake telemetry, or success-shaped fallbacks.
2. Any debug/replay mode must be explicit in UI, API responses, logs, and state. It cannot masquerade as a real car.
3. Recorded replay data is allowed only when captured from real hardware and clearly marked as replay/dev/test data.
4. If a real dependency is unavailable, production code must report degraded/unavailable state instead of silently returning fake success.
5. Static demo fixtures must not exist in user-facing or production paths; Monitor may provide manual command input and real-data replay for debugging.
6. Avoid vague placeholder implementations such as returning hardcoded success, generic "not implemented but OK" responses, fake action results, or UI-only state changes.
7. Production completion requires real-car run bundle evidence; replay/debug/mock evidence cannot count as production success.

## Boundary cleanup

### Robot side

1. Keep `MainController`, `EventBus`, `StateStore`, `DataBuffer`, `HAL`, and `SubModule` as the runtime base.
2. Add event-runtime governance before broad semantic/control rewiring:
   - classify events as domain, command, result, telemetry summary, or debug;
   - add trace/correlation/source-mode metadata for normalized event exports;
   - split command publish from action result;
   - add command arbitration for teleop, semantic planner, backend control, Monitor, workflow, and simulation takeover;
   - add managed queues for slow/remote handlers without putting local safety behind normal queues;
   - use hybrid placement: `core` envelope/trace helpers plus separate slow-path dispatcher/wrapper;
   - warn on synchronous handlers over 50 ms;
   - mirror critical safety events to high-priority trace after synchronous execution;
   - retain local trace files for 24 hours;
   - stream live trace over JSON WebSocket.
3. Split large modules only after their behavior is covered:
   - `teleop.py` into gamepad backends, mapping, and control dispatch.
   - `slam/__init__.py` into runtime, map IO, occupancy update, and remote sync.
   - `MonitorAPI.py` into route groups if it continues growing.
4. Add module profiles:
   - `minimal_car`
   - `dev_car`
   - `debug_real_car`
   - `full_ai_car`

### Semantic/action layer

1. Create unified Action Registry.
2. Make backend and robot use the same action schema.
3. Make `llm_agent` a compatibility/entry module instead of the owner of all planning/execution logic.
4. Keep `WorkflowEngine` for deterministic workflows and let PlanExecutor call it when appropriate.
5. Monitor manual semantic-command debugging must call this same production planner/validator/executor path, not a separate fake/demo path.
6. Add edge semantic planner as a separate worker/service so local models never block HAL, control loops, or EventBus handlers.
7. Add model artifact release preparation before production deployment: dev/staging/prod channels, download, checksum, COS upload, manifest, production install verification, and rollback metadata.

### Backend

1. Centralize device/resource authorization.
2. Centralize action validation and result persistence.
3. Keep robot safety validation on robot edge even if backend validates first.
4. Cloud/backend, compute worker, and frontend are containerized; robot edge uses systemd/script-managed services.
5. Robot network connections are outbound-only.
6. Updates use signed manifests with administrator-triggered apply in the first production-ready version.

### Frontend

1. Separate user components from Monitor/debug components.
2. Reuse task trace data model, but render different detail levels:
   - user: friendly progress
   - Monitor: raw plan/events/states

## Suggested implementation order

1. Add source-mode/capability manifest and command arbitration first.
2. Add event inventory, event envelope metadata, command/result split, and trace bridge.
3. Add the shared Action Registry and semantic/result trace types.
4. Add `semantic_planner` and `plan_executor` beside existing modules.
5. Route `llm_agent` production paths through semantic planner and PlanExecutor.
6. Add normalized backend telemetry/map/task streams.
7. Add navigation recovery, localization gates, and dynamic obstacle integration.
8. Add frontend task/map/camera rendering from the shared trace.
9. Add model release-preparation tooling and production model install verification.
10. Add administrator-facing model/planning mode management using product names, not raw model jargon.
11. Refactor large files once behavior is protected.

## Implementation progress

1. Event runtime governance foundation is in place: envelope normalization, slow handler diagnostics, runtime command/result/trace events, trace recorder, managed dispatcher foundation, and Monitor diagnostics endpoint.
2. Source-mode/capability manifest and shared Action Registry are in place, with Monitor endpoints for capability and action-registry inspection.
3. Shared semantic plan/trace events and state keys are in place.
4. `semantic_planner` now provides a deterministic registry-backed hot-command planner that emits `PlanCandidateEvent` and never directly executes hardware actions.
5. `plan_executor` now consumes accepted cached plan candidates, validates actions through Action Registry and Capability Manifest, publishes real adapter events, waits for configured observation events, and emits plan/step result events.
6. Direct `llm_agent` dispatch remains compatibility/debug migration surface; production semantic flows should route through SemanticPlanner plus PlanExecutor after parity expands.
7. `llm_agent` production defaults now route keyword and LLM action outputs through `SemanticRequestEvent`; old direct dispatch requires an explicit compatibility flag.
8. PlanExecutor command steps now go through EventRuntime arbitration before adapter execution, and simulation takeover now safe-stops/disables teleop before simulation mode becomes active.
9. `telemetry_bridge` now normalizes low-rate robot streams into shared pose, battery, IMU, health, camera, LiDAR summary, map, action, and control telemetry events/states for Monitor, backend, and user frontend.
10. Backend conversation/control paths now consume the shared Action Registry, generate planner tools from it, normalize legacy aliases to product-level ops, expose `/api/control/actions`, and persist command-channel acceptance records without claiming robot execution success.
11. Monitor now includes a Runtime page backed by real runtime/telemetry/capability/action-registry endpoints, showing source mode, production eligibility, pose/battery/health summaries, slow handler diagnostics, capability matrix, and action availability.
12. Backend MQTT control payloads now carry product-level op fields compatible with the robot MQTT client, and robot-side remote control messages enter the PlanExecutor path through plan candidate/accepted events instead of remaining as unhandled ad hoc commands.
13. Mobile frontend device, map, and conversation pages now use shared Action Registry command shapes and user-facing action-status copy that does not conflate backend `accepted` with robot execution success.
14. Robot-side `RuntimeActionResultEvent` now publishes to backend MQTT events as `action_result`; backend stores the terminal result by `command_id` and broadcasts it over the device WebSocket for user-facing status updates.

## Things not to do first

1. Do not replace all robot-side modules with text2action abstractions.
2. Do not move core hardware control to backend.
3. Do not make LLM planning a hard dependency for basic movement.
4. Do not remove Monitor until the new console covers existing debug workflows.
5. Do not merge user frontend and Monitor UI just to save pages.
