# 06 - Monitor Telemetry Console

## Target role

Monitor is the engineering and operations console. It is not the ordinary user product interface.

## Deployment model

```text
Robot edge
  MonitorTelemetryAgent
    - collect module state
    - collect StateStore diffs
    - collect key EventBus events
    - collect HAL summaries
    - collect logs and errors
    - accept controlled debug commands
    - rate limit and reconnect

Developer machine
  Monitor Console
    - direct local connection to car-side Monitor service first
    - heavy UI
    - filtering/search
    - workflow graph rendering
    - history cache
    - diagnostics export
```

## Car-side telemetry/debug agent

Monitor is a local engineering/debug path first. It can keep a direct connection while an operator is actively debugging, but this must not become a production requirement for ordinary user operation. Monitor and physical gamepad controls are debugging/development tools, not ordinary product controls.

Monitor capability boundary:

1. Monitor has full DAG/event/state/log/single-step/override debugging capability.
2. These capabilities are available only in development/debug mode.
3. Ordinary user frontend must not expose Monitor debug controls or raw internals.

Simulation/dev boundary:

1. Simulation entry is Monitor/development mode only.
2. Entering simulation safe-stops the real car and routes all relevant inputs to simulation.
3. Replay data is for debugging and regression only; it cannot count as production acceptance success.
4. `source_mode` is visible in Monitor for real/replay/debug/sim data.
5. Real-car controls require explicit re-enable after leaving simulation.

Responsibilities:

1. Stream module health, event summaries, state diffs, HAL summaries, and log tail.
2. Stream semantic plan trace and action results.
3. Support controlled commands:
   - module reload
   - debug session enter/exit
   - command injection in dev mode
   - trace export
   - safe config read/update
4. Avoid heavy querying/rendering on the car.

## Monitor pages

| Page | Required content |
|---|---|
| Overview | profile, platform, uptime, CPU/memory, module health, network, device connection |
| Modules | Chinese aliases, enabled status, dependencies, reload, config summary |
| Events | Chinese aliases, filters, key event highlights, export trace |
| State | StateStore groups, search, diff, change frequency |
| HAL | motor, camera, mic, speaker, LiDAR, gamepad diagnostics |
| Debug tools | source-mode, pose/map preview, LiDAR/frame replay diagnostics, navigation/gamepad diagnostics |
| Semantic planning | input, intent route, Plan JSON, validation, repair, confirmation, execution |
| Workflow debugger | Dify-like graph plus debugger controls: run, pause, single-step, retry, skip when safe, abort |
| Logs | module logs, stack traces, diagnostic package |
| Config | safe online fields, risky field warnings, restart-required markers |

## Event aliasing

All Monitor event displays should support:

1. raw event class
2. Chinese alias
3. module source
4. severity/category
5. correlation ID/task ID

## Debug-session safety requirements

1. Monitor debug tools must never masquerade as production readiness.
2. Real hardware chassis is stopped before any debug mode that changes control routing.
3. Exiting a debug session clears debug control state.
4. Real hardware control resumes only after an explicit operator action.
5. Monitor shows whether each command went to real hardware, recorded replay, or another debug source.

## Semantic command debugging

Monitor may provide a manual input box for fuzzy user instructions, but this is a real-code-path debugging tool, not a mock/demo feature.

Default behavior:

1. Parse the instruction through the real backend `semantic_planner`.
2. Load the real Action Registry.
3. Validate parameters, platform capability, permissions, risk level, map/pose availability, and hardware state.
4. Show generated candidate plans when ambiguity exists.
5. Allow operator to run the whole plan or single-step through actions like a code debugger.
6. Allow real-car execution only when an operator explicitly enters a real execution session and passes risk gates.

Execution safety:

1. Real-car execution requires operator permission.
2. Motion or high-risk actions require UI confirmation and visible stop/abort controls.
3. The input context must come from real current robot/backend state when executing.
4. Replayed or debug context can be used only for plan preview, not real execution.
5. No vague success response is allowed; every step must end with accepted/running/succeeded/failed/rejected/timeout/aborted.
6. Direct-run and single-step controls must both go through the same validator/executor/result path.

Trace visibility:

1. Show complete details suitable for engineering debugging.
2. Top-level view: input, selected candidate, parsed intent, action sequence, risk, preconditions, result.
3. Expanded view: LLM raw output, repair process, registry validation, EventBus events, StateStore changes, module logs, backend messages, robot action results.
4. Debugger view: current step pointer, breakpoints/watchers, action parameters, execution duration, retry count, observation, and last error.

Failure policy:

1. Motion-related failure immediately stops the plan and triggers safe stop if needed.
2. Non-motion actions may retry according to Action Registry configuration.
3. After retry exhaustion, stop the plan and show the real error, source module, action ID, and suggested next diagnostic step.
4. Never convert backend-send success into action success; real robot acknowledgement/result is required.
5. User-facing failure is simplified; Monitor keeps the full internal failure trace.

## Trace visualization

Monitor should show the full internal chain:

```text
ASR/text input
  -> backend intent route or planner
  -> candidate plan selection if ambiguous
  -> plan validation
  -> confirmation
  -> robot safety/capability validation
  -> step dispatch
  -> EventBus event
  -> module state/result
  -> observation
  -> watcher/retry/replan
```

## First implementation order

1. Normalize telemetry event envelope.
2. Add semantic/action trace events to backend and robot.
3. Add Monitor pages for Action Registry, Plan Trace, and Workflow Debugger.
4. Improve debug pages around map, pose, stream source, and command routing status.
5. Add diagnostics export.
6. Add semantic command debug page using the real backend planner and robot executor path.

## Implementation progress

1. Monitor now has a dedicated Runtime page that reads real `/api/event_runtime/diagnostics`, `/api/telemetry/summary`, `/api/capabilities`, and `/api/action_registry` endpoints.
2. The Runtime page surfaces `source_mode`, production-acceptance eligibility, pose, battery/health, slow handler diagnostics, active runtime command domains, capability status, and Action Registry availability.
3. The page uses existing robot state and normalized telemetry; it does not introduce mock telemetry or fake action success.
4. Monitor now exposes `/api/task_trace` and renders a task/action trace from semantic, PlanExecutor, runtime result, navigation, and exploration events.
