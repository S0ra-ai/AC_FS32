# 04 - text2action Migration

## Source project

Path: `E:\Project\text2action`

## Reuse

| text2action component | AC_FS32 target |
|---|---|
| `core/dsl.py` Plan/Step/Watcher/Observation | shared Plan schema for robot edge and backend |
| `core/registry.py` ActionRegistry concept | shared `config/action_registry.json` and robot capability manifest |
| `core/intent_router.py` | robot-edge local command fast path plus backend fallback |
| `core/planner/mini.py` | robot-edge offline MiniPlanner for small/local semantic commands |
| `core/planner/service.py` | backend planner service for complex or remote semantic planning |
| `core/planner/repair.py` | backend and edge plan repair where feasible |
| `core/executor/watcher.py` | robot-side `src/sub/plan_executor/watcher.py` plus backend task watcher |
| prompts and `plan.gbnf` | backend planner prompts/schema, versioned with Action Registry |
| Web trace concepts | Monitor and user task timeline components |

## Do not directly reuse

1. text2action async EventBus.
2. Direct `ISkillPort.execute()` hardware execution loop.
3. Demo web app as a replacement for current frontend or Monitor.

## Target modules

```text
backend/semantic_planner/
  router.py
  service.py
  intent_router.py
  repair.py
  schemas.py
  prompts/

shared/action_registry.json or config/action_registry.json
  - complete action schema
  - platform/capability metadata
  - risk and precondition metadata

src/sub/semantic_planner/
  __init__.py
  events.py
  states.py
  intent_router.py
  mini_planner.py
  local_planner.py

src/sub/plan_executor/
  __init__.py
  events.py
  states.py
  executor.py
  watcher.py
  observation.py
```

## Semantic pipeline

```text
input text or ASR
  -> robot-edge local router for hot commands
  -> robot-edge local MiniPlanner when offline-capable model is available
  -> backend planner for complex/remote commands when connected
  -> candidate plans if ambiguous
  -> user selects/confirms candidate
  -> Plan validator and repair
  -> robot-side capability/safety validation
  -> PlanExecutor
  -> EventBus/WorkflowEngine
  -> Observation and ActionResult
  -> trace to Monitor/backend/frontend
```

First-version ownership:

1. Robot edge must support offline local parsing for common commands through text2action `IntentRouter` and, where hardware/model budget allows, `MiniPlanner`.
2. Backend owns complex semantic planning, ambiguous candidate generation, heavy repair, and remote user-command planning.
3. Robot edge validates capability, state, map/localization, risk, and safety, then accepts or rejects both local and backend plans.
4. Robot edge executes only actions present in the Action Registry and reported as supported by the current platform.
5. Unsupported actions must return explicit `unavailable` or `unsupported` results, never vague success.
6. Backend may propose a plan, but robot acceptance is required before execution.
7. If the local model is unavailable, the robot still keeps deterministic command-word routing for critical commands such as stop, pause, return, and simple named-space navigation.

## Edge planner runtime budget

Target hardware: Raspberry Pi 5, 8 GB RAM.

Runtime selection:

1. Always try deterministic `IntentRouter` first for hot commands.
2. Default local model tier is 0.5B GGUF with MiniPlanner.
3. 1.5B local model is optional for stronger local planning when installed and resources permit.
4. Backend planning remains the stronger online fallback for complex or ambiguous commands.
5. If local parsing fails while online, request backend planning.
6. If local parsing fails while offline, return an explicit "cannot parse offline" result plus supported command suggestions.

Latency and UX:

1. IntentRouter target: under 100 ms.
2. MiniPlanner target on Raspberry Pi 5: best effort p50 under 2 seconds after model warmup.
3. If local planning takes more than a short UX threshold, user UI should show "understanding" state instead of blocking.
4. Semantic planning must never block motion control, safety loops, HAL callbacks, or EventBus handlers.

Threading/process policy:

1. Router can run in-process because it is deterministic and lightweight.
2. MiniPlanner runs in an isolated low-priority worker process or service.
3. MiniPlanner is allowed only in safe control states or for non-motion planning.
4. Planning has timeout/cancel support; timeout returns a real failure state and does not fake success.

Model release policy:

1. Development machine and production car should use the same model artifact versions.
2. Default production artifact is 0.5B GGUF.
3. Larger models such as 1.5B are optional installable artifacts.
4. Model files are not committed to source control.
5. Release preparation downloads models on a development machine, verifies checksums, uploads approved artifacts to COS, and publishes a manifest.
6. Production installation downloads models from COS using the manifest and verifies checksums before enabling the tier.
7. Use `dev`, `staging`, and `prod` channels.
8. Versioning combines AC_FS32 project version, model version, tier, and exact file hash.
9. Manifest entries include model name, tier, version, COS key/URL, sha256, size, quantization, minimum hardware, compatible Action Registry version, compatible AC_FS32 version, rollback version, enabled flag, and release date.
10. Default model downloads during install/upgrade scripts; enhanced models are administrator-triggered.
11. Keep the current and previous usable artifact per tier; failed update rolls back automatically and administrators can switch manually.
12. UI can expose stronger planning only when the required local model or online backend route is available.
13. User-facing names must avoid raw model jargon:
    - `standard_understanding`: default local 0.5B path, displayed as "标准理解".
    - `enhanced_understanding`: optional local 1.5B path, displayed as "增强理解".
    - `online_enhanced_understanding`: backend/cloud path, displayed as "在线增强".

## Action registry fields

Every action must define:

1. `op`: stable machine name, for example `move.drive`.
2. `name_zh`: Chinese display name.
3. `description`.
4. `params_schema`.
5. `platforms`: test/car/future.
6. `risk_level`: safe, needs_confirm, dangerous, disabled.
7. `preconditions`: module state, HAL availability, map/localization requirements.
8. `event_class` or `workflow_id`.
9. `observation`: expected state/event result.
10. `timeout_ms`.
11. `retries`.

## First action namespaces

| Namespace | Examples |
|---|---|
| `move.*` | `move.drive`, `move.stop`, `move.turn`, `move.goto`, `move.follow_path` |
| `perceive.*` | `perceive.scan`, `perceive.detect_object`, `perceive.track_person` |
| `map.*` | `map.start`, `map.stop`, `map.save`, `map.load`, `map.reset` |
| `interact.*` | `interact.say`, `interact.ask_confirm` |
| `system.*` | `system.self_check`, `system.set_mode`, `system.report_status` |
| `workflow.*` | `workflow.start`, `workflow.abort`, `workflow.wait` |

Coverage rule:

1. Try to register all meaningful existing module capabilities, including movement, mapping, camera, perception, voice, audio/TTS, gamepad/control, workflow, and system status.
2. A registered action can be `available`, `degraded`, `unsupported`, or `disabled` for the current platform.
3. Unimplemented module capabilities must be listed as unsupported with a clear reason instead of being hidden or mocked.
4. Frontend and Monitor render unsupported actions as unavailable, not as executable placeholders.

## Migration order

1. Inventory existing robot/backend/workflow/module capabilities and create the first Action Registry as completely as practical across real supported robot capabilities.
2. Add registry validation in backend and robot startup.
3. Add robot capability manifest reporting to backend.
4. Port text2action IntentRouter to robot edge for offline hot commands.
5. Port text2action MiniPlanner as the default 0.5B robot-edge local semantic path for Raspberry Pi 5 8 GB, with 1.5B as optional stronger tier.
6. Add backend Plan DSL, candidate-plan response, validator, and repair.
7. Add trace event definitions and task stream schema.
8. Add PlanExecutor for safe EventBus/WorkflowEngine dispatch on the robot.
9. Add backend planner via existing `llm_service`.
10. Redirect backend `conversation.workflow_planner` to the unified registry.
11. Ensure robot `llm_agent` cannot bypass registry validation/executor.
12. Add explicit unsupported/unavailable responses for every registry action the current platform cannot execute.
13. Add model release-preparation tooling: download, checksum, COS upload, manifest publish, and production install verification.

## Refactor decision

text2action should be integrated through adapters, not used to replace the AC_FS32 runtime.

1. Keep `MainController`, `EventBus`, `StateStore`, `DataBuffer`, `StreamChannel`, `HAL`, `SubModule`, and `WorkflowEngine`.
2. Add `semantic_planner` and `plan_executor` beside existing modules.
3. Move action schema ownership out of `llm_agent` into a shared registry.
4. Make `llm_agent` a compatibility/conversation entry that submits semantic requests and narrates results.
5. Retire direct production action dispatch after the PlanExecutor reaches parity.

## Atomic actions versus composed shortcuts

1. Atomic actions are project-defined, release-versioned capabilities.
2. Users cannot create new runtime atomic actions.
3. The first registry should cover real supported robot capabilities as completely as practical because user instructions may reference many capabilities.
4. A later Apple Shortcuts-style feature may let users compose higher-level workflows from approved atomic actions.
5. Those composed workflows are not new atomic actions and must still pass registry validation, permissions, risk checks, and robot-side safety validation.
6. Treat the atomic action registry as a release-time product artifact. Users cannot add arbitrary actions at runtime.
7. Re-plan the atomic action catalog into stable product-level operations instead of mechanically copying the current `llm_agent` action names.
