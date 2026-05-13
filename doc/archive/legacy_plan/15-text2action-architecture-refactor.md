# 15 - text2action and Architecture Refactor Strategy

## Conclusion

AC_FS32 needs a targeted architecture refactor, but not a big-bang rewrite.

Keep the current event-driven robot runtime:

1. `MainController`
2. `EventBus`
3. `StateStore`
4. `DataBuffer`
5. `StreamChannel`
6. `HAL`
7. `SubModule`
8. `WorkflowEngine` during migration

Refactor the semantic/action/control boundary around them. The current issue is not that the runtime architecture is unusable; the issue is that semantic parsing, action schema, direct event dispatch, workflow execution, backend planning, Monitor trace, and user task state are not yet owned by one coherent contract.

## Current architecture diagnosis

| Area | Current state | Problem |
|---|---|---|
| `llm_agent` | Owns conversation, keyword matching, LLM call, action registry, action dispatch, TTS response | Too many responsibilities; it can bypass future validator/executor semantics |
| `ActionDispatcher` | Dynamically imports event classes and publishes events | Reports success when event dispatch succeeds, not when the real robot action completes |
| `KeywordMatcher` | Local hot-command parser | Duplicates text2action `IntentRouter`; not Plan DSL based |
| `config\llm_agent.json` action registry | Robot-local action config | Not shared with backend/frontend/Monitor; schema lacks full capability/risk/observation contract |
| `WorkflowEngine` | Deterministic DAG/event workflow runtime | Useful and should stay, but not the same thing as semantic planning |
| Backend control/conversation | Has separate action/control definitions | Duplicates robot action schema and can drift |
| Monitor/user frontend | Needs workflow/task visualization | Cannot be correct until trace/result schema is normalized |

## text2action reuse boundary

Reuse these concepts/code with adapters:

| text2action part | AC_FS32 use |
|---|---|
| `Plan`, `Step`, `Watcher`, `Observation` DSL | Shared semantic plan wire format |
| `ActionRegistry` concept | Shared action/capability/risk registry |
| `IntentRouter` | Robot-edge deterministic offline hot path |
| `MiniPlanner` | Optional robot-edge local model planner in isolated worker |
| `WatcherEngine` | Runtime interruption/replan conditions |
| GBNF constrained output | Backend/local planner output guard |
| Trace events | Monitor full graph and user simplified timeline |

Do not directly reuse:

1. text2action's async EventBus as the robot runtime bus.
2. text2action hardware skill execution loop as a replacement for HAL/SubModule.
3. text2action demo web app as Monitor or product frontend.
4. mock tests or mock backends as production acceptance.

## Target semantic/control architecture

```text
Voice / text / backend task / Monitor command
  -> SemanticPlanner request
  -> IntentRouter fast path
  -> MiniPlanner local worker when available and safe
  -> Backend planner for complex/remote/ambiguous commands
  -> Candidate plans if ambiguous
  -> User/operator confirmation when required
  -> PlanValidator
       checks action registry, platform, capability manifest, map, pose, battery, control owner, risk
  -> PlanExecutor
       runs EventBus action adapter or WorkflowEngine adapter
  -> Observation / ActionResult / Watcher
  -> Trace stream to Monitor, backend, and user frontend
```

## Proposed module boundaries

### Robot edge

```text
config/action_registry.json
  Shared action schema, risk, platform, preconditions, event/workflow adapter, observations.

src/core/pub/event/semantic.py
  SemanticRequestEvent, PlanCandidateEvent, PlanAcceptedEvent,
  PlanRejectedEvent, PlanStepStartedEvent, PlanStepFinishedEvent,
  PlanFinishedEvent, PlanAbortEvent, PlanTraceEvent.

src/core/pub/states/semantic.py
  Planner/executor state keys, current task/plan/step, last failure, model mode.

src/sub/semantic_planner/
  Owns IntentRouter, MiniPlanner worker bridge, backend planner fallback,
  candidate generation, and plan preview.

src/sub/plan_executor/
  Owns PlanValidator, action adapter, workflow adapter, observations,
  watcher evaluation, retries, abort/replan handoff, and trace.

src/sub/llm_agent/
  Compatibility entry only: conversation/RAG/TTS surface.
  It should submit SemanticRequestEvent and render PlanExecutor result;
  it should not directly publish hardware/control actions in production.
```

### Backend

```text
backend/semantic_planner/
  Uses the same action registry version.
  Handles complex/remote planning, candidate plans, plan repair, task persistence.

backend/task_trace/
  Persists accepted/running/succeeded/failed/rejected/timeout action states.
```

### Frontend and Monitor

```text
Monitor
  Full plan graph, events, state diffs, action observations, watcher triggers,
  retries, aborts, single-step controls, source-mode labels.

User frontend
  Current task, candidate choice, confirmation card, simplified progress,
  battery, camera, map/pose, final result/failure reason.
```

## Refactor sequence

### Phase 0 - Safety and no-mock foundation

1. Add source-mode and hardware capability manifest first.
2. Add command arbitration so every motion/control command has an owner and route.
3. Ensure simulation/debug takeover cannot command the real car accidentally.

### Phase 1 - Shared action schema

1. Create `config/action_registry.json`.
2. Convert current `config\llm_agent.json` action definitions into the shared schema.
3. Add fields:
   - `op`
   - `name_zh`
   - `description`
   - `params_schema`
   - `platforms`
   - `risk_level`
   - `capability_required`
   - `preconditions`
   - `adapter_type`: `event` or `workflow`
   - `adapter_target`
   - `observation`
   - `timeout_ms`
   - `retries`
   - `unsupported_reason`
4. Validate the registry at startup on robot and backend.

### Phase 2 - Semantic planner adapter

1. Add `src/sub/semantic_planner`.
2. Port/adapt text2action `IntentRouter` to emit AC_FS32 `Plan` objects.
3. Keep current `KeywordMatcher` only as a temporary compatibility shim or remove it after router coverage matches it.
4. Add MiniPlanner as an isolated low-priority worker, not inside EventBus handlers.
5. Add backend planner fallback contract.

### Phase 3 - PlanExecutor

1. Add `src/sub/plan_executor`.
2. Convert actions to EventBus events or legacy WorkflowEngine definitions through adapters during migration.
3. Wait for real observations where available:
   - navigation status
   - chassis status
   - map events
   - perception result
   - TTS completion
   - module health
4. Emit action states: accepted, running, succeeded, failed, rejected, timeout, aborted.
5. Add Watcher support for battery, obstacle, localization confidence, timeout, and user abort.
6. Migrate existing deterministic workflow definitions into Plan DSL or PlanExecutor-native workflow steps.
7. After parity is proven, retire WorkflowEngine as a separate execution owner; keep only compatibility loading if needed for old workflow config.

### Phase 4 - llm_agent reduction

1. Stop direct `ActionDispatcher.dispatch()` in production paths.
2. `llm_agent` sends semantic requests and narrates results.
3. Keep legacy direct dispatch behind a debug/compat flag only, clearly labeled non-production.
4. Move action registry ownership out of `llm_agent`.

### Phase 5 - Cross-system task trace

1. Stream Plan/Step/Observation events to Monitor.
2. Persist task/action results in backend.
3. User frontend renders simplified task timeline from the same trace.
4. Monitor renders full debug graph from the same trace.

### Phase 6 - Large-module cleanup after behavior is protected

Only after the semantic/control path and tests are in place:

1. Split `teleop.py` into backends, mapping profiles, normalization, routing.
2. Split `slam/__init__.py` into runtime, map update, remote sync, lifecycle.
3. Split Monitor API routes if needed.
4. Keep controller and HAL stable unless field validation exposes a specific bug.

## Why not rewrite the whole architecture

1. Current EventBus/SubModule/HAL structure already matches the hardware abstraction and hot-reload goals.
2. A rewrite would risk breaking working bottom-layer hardware paths.
3. text2action is a planning/execution abstraction, not a replacement for AC_FS32's robot runtime.
4. Production needs real-car safety and no-mock guarantees before large code movement.

## What must change

1. Action dispatch can no longer mean success.
2. Action schema cannot live only in `llm_agent`.
3. Backend, robot, Monitor, and user frontend cannot each invent their own action/task model.
4. Semantic planning must not directly command hardware without robot-side validation.
5. Debug/simulation/replay paths must be labeled and cannot satisfy production acceptance.

## Recommended decision

Proceed with a staged refactor:

1. Keep current runtime base.
2. Introduce shared Action Registry and Plan DSL.
3. Add `semantic_planner` and `plan_executor` beside existing modules.
4. Route new semantic flows through them.
5. Gradually retire direct `llm_agent` dispatch once parity is proven.
6. Make PlanExecutor the long-term replacement for WorkflowEngine as the execution owner, but migrate through compatibility adapters instead of deleting WorkflowEngine first.

## Confirmed decisions from review

| Decision | Choice |
|---|---|
| Action Registry source of truth | Atomic actions are a fixed product capability set prepared before release. Users cannot add arbitrary actions at runtime. Start with repository-local `config/action_registry.json`, version it with the release, and later generate backend/frontend types from it. |
| Atomic action planning | Re-plan the atomic action catalog instead of mechanically copying `config\llm_agent.json`. Use existing real supported module capabilities as evidence and cover them as completely as practical, but design stable product-level ops before release. |
| `llm_agent` legacy dispatch | Redesign around SemanticPlanner + PlanExecutor. Direct `llm_agent` dispatch is not the target architecture; keep only temporary debug/compat if needed during migration. |
| text2action reuse style | Move text2action into AC_FS32 first, then refactor it into AC_FS32 module boundaries and runtime conventions. |
| First implementation batch | The target scope is all of it. Execution still follows dependency order so safety/source-mode, registry, events, planner, executor, backend/frontend trace, and UI do not diverge. |
| PlanExecutor and WorkflowEngine | PlanExecutor replaces WorkflowEngine as the long-term execution owner. Migrate through adapters and parity checks; do not remove working workflow behavior before equivalent PlanExecutor behavior exists. |
| Backend/frontend timing | Define the shared schema now and add minimal backend/Monitor/user consumers early. Backend and frontend should not invent separate task/action models. |

## Fixed atomic action policy

1. Atomic actions are release artifacts, not user-authored plugins.
2. Every release ships a fixed, validated `action_registry` version.
3. Backend, robot edge, Monitor, and user frontend must agree on this version.
4. The registry can mark actions as `available`, `degraded`, `unsupported`, or `disabled` for a device, but ordinary users cannot add new ops.
5. Administrator-facing controls may enable installed capability tiers or model tiers, but they do not create arbitrary new robot actions.
6. Any new action requires code, validation, documentation, and release-version update.
7. The first registry should cover real supported robot capabilities as completely as practical because user instructions may reference many capabilities.
8. A later Apple Shortcuts-style feature may allow users to compose higher-level workflows from approved atomic actions.
9. Composed workflows are not new atomic actions and must still pass registry validation, permissions, risk checks, and robot-side safety validation.

## Implementation progress

1. `config\action_registry.json` is now the shared repository-local action catalog with product-level ops, capability requirements, risk levels, adapter targets, observations, timeouts, and unsupported reasons.
2. `src\core\action_registry.py` validates the registry and evaluates action availability through the capability manifest.
3. `src\core\pub\event\semantic.py` and `src\core\pub\states\semantic.py` define the shared semantic request, candidate plan, acceptance, step, finish, abort, trace, and state contracts.
4. `src\sub\semantic_planner\` is implemented as the first robot-edge planner module. The initial version is a deterministic hot-command router backed by Action Registry and Capability Manifest. It emits preview plans and rejects unsupported or unavailable commands instead of mocking a plan.
5. `config\semantic_planner.json` documents the first local Chinese hot-command routes for stop, movement presets, and buzzer feedback. These routes generate `PlanCandidateEvent` only; execution remains separate.
6. `src\sub\plan_executor\` is implemented as the first registry-backed execution owner. It caches candidate plans, starts only accepted plans, validates current capability/source mode, publishes real EventBus adapter events, waits for configured observation events, and emits `PlanStepStartedEvent`, `RuntimeActionResultEvent`, `PlanStepFinishedEvent`, and `PlanFinishedEvent`.
7. `config\plan_executor.json` records the executor runtime options. `config\submodules.json` starts `semantic_planner` and `plan_executor` as robot-side modules.
8. Tests cover planner candidate generation, unsupported-command rejection, planner-to-executor event adapter execution, PlanExecutor observation waiting, Action Registry validation, capability evaluation, and event-runtime governance.
9. `semantic_planner` now supports multi-step route `steps` as a small Plan DSL, applies Action Registry parameter defaults, and rejects invalid parameter types before candidate publication.
9. `llm_agent` now defaults to `semantic_pipeline.enabled=true` and `legacy_direct_dispatch_enabled=false`. Keyword and LLM action outputs are submitted as `SemanticRequestEvent` context instead of directly publishing hardware/control events.
10. Backend conversation planning now generates LLM tools from the same shared Action Registry, maps tool calls back to product-level ops, and persists backend command-channel acceptance records. These records distinguish `accepted` from robot-side `succeeded`.
10. `semantic_planner` maps legacy `llm_agent` action strings such as `forward(0.3,2.0)` into shared product ops such as `move.forward`, so migration keeps old prompt/action outputs without bypassing Action Registry and PlanExecutor.
11. Direct `ActionDispatcher` remains only as an explicitly enabled compatibility/debug path and must not be treated as production action success.
12. `telemetry_bridge` emits normalized action summaries from `RuntimeActionResultEvent`, which gives Monitor and user/frontend task timelines a shared action-result source instead of parsing raw legacy action dispatch.
