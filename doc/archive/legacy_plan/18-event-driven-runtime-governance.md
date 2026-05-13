# 18 - Event-Driven Runtime Governance

## Conclusion

Keep AC_FS32 event-driven, but do not keep the current prototype semantics as-is.

The current `EventBus` is useful as an in-process module decoupling primitive, but it is synchronous, handler-order dependent, and has no first-class command/result/trace contract. That is acceptable for early module wiring, but risky for a robot that needs safety, voice, planning, backend streaming, Monitor debugging, and real-car acceptance.

The plan is a staged governance refactor, not a rewrite:

1. keep `EventBus` and existing event classes working;
2. define event categories and ownership;
3. introduce command/result/observation semantics above the raw bus;
4. add queue/priority/isolation only where needed;
5. expose normalized traces to Monitor, backend, and user frontend;
6. migrate high-risk paths first, then clean up legacy direct dispatch.

## Current event-driven problems

| Area | Current state | Problem |
|---|---|---|
| Dispatch model | `EventBus.publish()` calls handlers synchronously in the publisher thread | Slow handlers can block the caller, including control, voice, workflow, or Monitor paths |
| Event semantics | Most events are plain dataclasses with `source`, `event_id`, and `timestamp` only | No required `trace_id`, `correlation_id`, `task_id`, `priority`, `source_mode`, or risk metadata |
| Action completion | Many flows treat event publish success as action success | Publishing an event only proves delivery to handlers, not that the robot moved, stopped, spoke, mapped, or failed |
| Handler ownership | Any module can subscribe/publish broad event types | Hard to know which module owns side effects, retries, and safety validation |
| Ordering | Handler order follows subscription order | Not a declared control policy; difficult to debug and unsafe for competing control sources |
| Backpressure | No queue depth, drop policy, or rate limit | High-rate telemetry must not flood business/control events |
| Error handling | Handler exceptions are logged and isolated | Errors are not always converted into structured `ActionResult`, `Observation`, or task trace records |
| Observability | Monitor can inspect events, but event traces are not a complete causal graph | User frontend and backend cannot reliably render task progress from raw events |
| Cross-process boundary | Robot, backend, compute, and frontend need shared stream contracts | The in-process `EventBus` cannot be the cloud protocol; it needs adapters and normalized envelopes |

## Design principle

Do not make the raw `EventBus` the product contract.

Use the raw bus for robot-local module decoupling. Use a normalized event envelope and task/action trace as the product/debug contract.

```text
Raw module event
  -> Event envelope
      source_mode, trace_id, correlation_id, causation_id, priority, domain, risk
  -> Command / Observation / ActionResult / Trace records
  -> Monitor full graph
  -> Backend persisted task trace
  -> User simplified task timeline
```

## Event categories

### 1. Domain events

Facts that happened:

1. system lifecycle;
2. module lifecycle;
3. sensor/health observations;
4. map lifecycle;
5. navigation state;
6. voice/semantic state;
7. task/plan/step progress.

Domain events should be appendable to trace and replayable for debugging. They should not directly mean "do something dangerous".

### 2. Command events

Requests to do something:

1. movement/control command;
2. stream start/stop command;
3. map activation command;
4. TTS/audio command;
5. module reload command;
6. workflow/plan execution command.

Command events must have an owner, risk level, timeout, source, and expected observation/result. Motion-related commands must pass command arbitration and robot-side validation.

### 3. Result events

Explicit outcome of commands:

1. accepted;
2. running;
3. succeeded;
4. failed;
5. rejected;
6. timeout;
7. aborted;
8. superseded.

Result events are required for anything shown as task progress in Monitor, backend, or user frontend.

### 4. Telemetry stream events

High-rate or semiraw data:

1. pose;
2. LiDAR summaries;
3. camera session metadata;
4. battery/health;
5. map deltas;
6. gamepad/control samples.

High-rate raw data should prefer `StreamChannel`, dedicated uplink buffers, or backend/compute stream protocols. `EventBus` should carry summaries, lifecycle, and backpressure state, not every frame.

## Event envelope contract

Add a normalized envelope model without breaking existing event dataclasses.

Required on new normalized events:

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

Compatibility rule:

1. existing dataclass events can keep their current fields;
2. adapters add missing envelope metadata when exporting to trace/backend/Monitor;
3. new command/result/semantic events should include the metadata directly or via a shared mixin/helper;
4. no production path may emit unlabeled replay/debug/sim data.

## Dispatch policy

### Keep synchronous publish for safe local facts

Synchronous `publish()` remains acceptable for:

1. lifecycle events;
2. low-rate state updates;
3. simple in-process notification;
4. deterministic startup/shutdown events;
5. compatibility paths.

### Add managed queues for risky or slow paths

Introduce a managed dispatcher layer for:

1. voice ASR/TTS work;
2. LLM/semantic planner calls;
3. backend/cloud calls;
4. compute/map uploads;
5. Monitor export;
6. action execution orchestration;
7. any handler that can block beyond a small budget.

The managed dispatcher should support:

1. named queues by domain;
2. priority classes;
3. max queue depth;
4. drop/coalesce policy for telemetry;
5. timeout;
6. structured failure result;
7. trace emission;
8. shutdown drain policy.

### Critical safety path

Safety stop, command arbitration, and hardware safe-stop must not wait behind normal events.

Rules:

1. stop/cancel/safety commands have critical priority;
2. stale or lost controller heartbeat triggers safe-stop locally;
3. simulation takeover first safe-stops real car, then routes inputs to simulation;
4. backend/cloud cannot override local safety decisions;
5. Monitor debug commands require explicit mode and confirmation.

## Command arbitration layer

The event problem is tightly coupled with command ownership.

Add a command arbitration contract before broad PlanExecutor rollout:

```text
input source
  voice | user frontend | Monitor | backend | gamepad | workflow | simulation
    -> command router
    -> owner/priority/risk check
    -> capability and mode validation
    -> action command event
    -> executor/adapter
    -> observation/result event
```

Arbitration must answer:

1. who currently owns movement control;
2. whether a new command can preempt the current owner;
3. whether it is same-network manual control, backend task command, semantic plan, or simulation;
4. what happens on timeout, lost heartbeat, abort, or conflict;
5. what user/Monitor/backend sees as the final result.

## Relationship with PlanExecutor and WorkflowEngine

`PlanExecutor` becomes the long-term owner of command/result semantics.

`WorkflowEngine` remains a compatibility execution mechanism during migration:

1. PlanExecutor may call WorkflowEngine through an adapter;
2. WorkflowEngine `publish_event` is not considered action success by itself;
3. every event-backed step must declare expected observation/result and timeout;
4. old workflows are migrated only after parity tests prove equivalent behavior;
5. direct `llm_agent` event dispatch is debug/compat only after SemanticPlanner + PlanExecutor are ready.

## Monitor/backend/user trace model

One normalized trace feeds three views:

| Surface | Detail |
|---|---|
| Monitor | full event graph, raw event payloads, state diffs, queue lag, handler errors, source_mode, correlation chain |
| Backend | persisted task/action trace, result status, user confirmations, audit, stale/degraded markers |
| User frontend | simplified progress, confirmation cards, final result/failure reason, current robot state |

Trace records should include:

1. `trace_id`;
2. `task_id`;
3. `plan_id`;
4. `step_id`;
5. `action_id`;
6. `event_id`;
7. `causation_id`;
8. `source_mode`;
9. status;
10. user-visible summary;
11. full debug payload for Monitor/support.

## Migration phases

### Phase 0 - Event inventory and risk classification

1. Inventory all public events in `src/core/pub/event` and `src/sub/*/events.py`.
2. Inventory all `publish()` and `subscribe()` call sites.
3. Classify events as domain, command, result, telemetry, or debug.
4. Mark motion/safety/map/privacy events as high-risk.
5. Identify handlers that can block.

Output:

1. event catalog;
2. owner module per event;
3. risk class;
4. expected result/observation;
5. migration priority.

### Phase 1 - Envelope and trace metadata

1. Add shared metadata helpers or envelope adapters.
2. Add `trace_id`, `correlation_id`, `causation_id`, `source_mode`, priority, risk, and visibility to new normalized events.
3. Ensure existing events exported to Monitor/backend get metadata even if dataclasses stay unchanged.
4. Add source-mode labels in logs, Monitor, backend API, and user-visible trace.

### Phase 2 - Command/result split

1. Stop treating command event publishing as completion.
2. Define ActionResult/Observation events for controller, navigation, map, TTS, voice, semantic, and workflow paths.
3. Require timeouts and failure reasons for all action adapters.
4. Wire user/frontend progress from result/trace records, not raw publish success.

### Phase 3 - Command arbitration and safety priorities

1. Add a single command routing/arbitration module or core helper.
2. Route teleop, semantic planner, backend control, Monitor commands, workflow commands, and simulation takeover through it.
3. Define preemption, heartbeat, safe-stop, and exit-simulation restore rules.
4. Add tests for conflict, timeout, lost heartbeat, and debug-mode denial.

### Phase 4 - Managed dispatcher for slow paths

1. Keep EventBus synchronous for local facts.
2. Add managed queues for slow/remote paths.
3. Add per-domain queue depth, coalescing, timeout, error result, and shutdown drain.
4. Keep high-rate raw streams out of EventBus.

### Phase 5 - Trace bridge and observability

1. Add trace bridge from robot events/results to Monitor.
2. Add backend task trace persistence and stream API.
3. Add user frontend simplified progress stream.
4. Add Monitor views for event graph, queue lag, blocked handlers, and correlation chain.

### Phase 6 - Legacy cleanup

1. Migrate `llm_agent` direct dispatch to SemanticPlanner + PlanExecutor.
2. Migrate WorkflowEngine steps to PlanExecutor adapters with result expectations.
3. Split large modules only after event/result tests protect behavior.
4. Keep backward-compatible event aliases until all call sites move.

## Acceptance gates

1. No EventBus handler on a critical path performs long-running ASR, LLM, network, file upload, or heavy map work.
2. Publishing a command event never counts as task success without a result/observation event.
3. Every production task has `trace_id`, `action_id`, result state, failure reason, and source_mode.
4. Monitor can show the full causal chain for one task from user/voice/backend command to hardware/action result.
5. User frontend can show simplified progress from the same trace.
6. Backend persists action/task results with stale/degraded markers.
7. Simulation/replay/debug events are visibly labeled and cannot pass production gates.
8. Lost heartbeat, command conflict, blocked handler, queue overflow, and backend outage all produce explicit failure/degraded states.
9. Real-car run bundle contains event trace, logs, state snapshots, config, and relevant map/video evidence.

## Non-goals

1. Do not replace the entire robot runtime with an external message bus first.
2. Do not make ROS2, MQTT, Redis, or Kafka required for local safety/control.
3. Do not route raw camera frames or high-rate LiDAR frames through `EventBus`.
4. Do not expose raw event internals directly to ordinary users.
5. Do not break existing working modules before the new trace/result path has parity tests.

## Open decisions

All event-runtime governance decisions are now confirmed.

| Decision | Choice |
|---|---|
| Event runtime placement | Hybrid: keep envelope/trace helpers in `core`, implement slow-path managed dispatcher as a separate wrapper/module around `EventBus` |
| Sync handler warning budget | 50 ms per handler before warning and Monitor diagnostic event |
| Critical safety trace strategy | Execute synchronously first, then mirror to high-priority trace so safety is not delayed by normal queues |
| Event metadata migration | Legacy events are normalized by adapters; new normalized events must include required metadata |
| Local trace retention | Keep local robot trace files for 24 hours for disconnect recovery and diagnostics |
| Trace transport | JSON WebSocket for live robot/backend/Monitor/user task trace; high-rate mapping streams remain separate |

## Confirmed implementation shape

```text
core/EventBus.py
  Existing synchronous in-process bus remains compatible.

core/event_envelope.py
  Envelope helpers, metadata validation, source_mode/correlation helpers.

src/sub/event_runtime/
  Managed dispatcher for slow domains, trace bridge, queue metrics,
  handler budget monitoring, and adapters around legacy events.

PlanExecutor / CommandArbitration
  Own command/result semantics and safety priority.

Monitor / Backend / User Frontend
  Consume JSON WebSocket trace at different detail levels.
```

Confirmed rules:

1. Do not put local safety behind a normal queue.
2. Warn when synchronous handlers exceed 50 ms.
3. Mirror critical safety events to trace after synchronous execution.
4. Normalize legacy events through adapters instead of forcing a disruptive base `Event` migration first.
5. Require metadata on new normalized command/result/trace events.
6. Keep local trace files for 24 hours, then purge unless included in an explicit diagnostic/run bundle.

## Implemented foundation

1. `src/core/event_envelope.py` normalizes legacy `Event` dataclasses into envelope records.
2. `src/core/EventBus.py` records slow synchronous handler diagnostics with the confirmed 50 ms default budget.
3. `src/core/pub/event/runtime.py` defines normalized command, result, observation, trace, queue, and slow-handler events.
4. `src/sub/event_runtime/` provides command arbitration, managed slow-path dispatch, and local JSONL trace recording.
5. `config/event_runtime.json` and `config/submodules.json` register `EventRuntimeModule` as an auto-start module after logger.
6. `src/core/MonitorAPI.py` exports normalized event history and `/api/event_runtime/diagnostics`.
7. `scripts/audit_event_catalog.py` statically inventories event classes and EventBus publish/subscribe call sites.
8. `src/sub/llm_agent/action_dispatcher.py` now reports legacy direct dispatch as accepted/dispatched, not action execution success, and also emits `RuntimeActionResultEvent`.
9. `src/core/WorkflowEngine.py` mirrors `publish_event` steps as accepted runtime results while preserving existing workflow behavior.
10. `EventRuntimeModule` now subscribes to `RuntimeCommandEvent`, so normalized commands published on the bus pass through command arbitration and produce accepted/rejected runtime results.
11. `PlanExecutor` now publishes an arbitrated `RuntimeCommandEvent` before adapter execution and publishes terminal `RuntimeActionResultEvent` after observation, releasing the active command owner instead of relying on timeout expiry.
12. Simulation takeover now safe-stops the real car and disables teleop before simulation mode becomes active, routes control events to `SimulationRuntime` while active, and marks `teleop.real_car_reenable_required` on exit.
13. `src/core/pub/event/telemetry.py`, `src/core/pub/states/telemetry.py`, and `src/sub/telemetry_bridge/` provide normalized low-rate telemetry contracts and state snapshots without routing raw camera frames or high-rate LiDAR through EventBus.
14. `src/core/MonitorAPI.py` exposes `/api/telemetry/summary` so Monitor, backend, and user frontend can consume the same labeled telemetry state.
