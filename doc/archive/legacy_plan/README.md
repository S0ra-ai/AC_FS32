# AC_FS32 Legacy Planning Docs (Archived)

> **Archived 2026-05-13** — see CHANGELOG v0.7.11.8.
>
> These pre-TaskFlow `.plan/*.md` notes from the puppyfit / text2action
> migration era were moved out of `.plan/` so that directory is reserved for
> TaskFlow-managed content (`index.yaml`, `confirmed/`, `ideas/`,
> `preferences.yaml`).
>
> They are **historical reference only**. Many internal references
> (e.g. `text2action/`, old `docs/api/`, certain `bak/*` paths) describe code
> that has since been removed or restructured.
>
> For active planning and tracking, see:
> - `.plan/index.yaml`, `.plan/confirmed/*.yaml`, `.plan/preferences.yaml`
> - `doc/TaskFlow.md` — TaskFlow workflow guide
> - `CHANGELOG` — release / change history

---

# AC_FS32 Planning Index

This directory tracks the architecture and implementation plan for turning AC_FS32 into a production-style robot platform.

## Documents

| File | Purpose |
|---|---|
| `00-overview.md` | Program-level scope, goals, non-goals, and delivery waves |
| `01-decisions.md` | Confirmed decisions and open decisions |
| `02-current-capability-audit.md` | Current robot, backend, frontend, and Monitor capability audit |
| `03-target-architecture.md` | Target split across robot edge, product backend, user frontend, and Monitor console |
| `04-text2action-migration.md` | Migration plan for `E:\Project\text2action` semantic planning capabilities |
| `05-car-capability-completion.md` | Car-side navigation, backend mapping integration, obstacle avoidance, controller, real-car validation, and calibration completion plan |
| `06-monitor-telemetry-console.md` | Developer Monitor and car-side lightweight telemetry/debug agent plan |
| `07-product-backend-rbac.md` | Product backend, multi-user, multi-device, RBAC, telemetry, map, and task APIs |
| `08-mobile-user-frontend.md` | User-facing mobile-first frontend plan |
| `09-refactor-roadmap.md` | Refactor order and module boundary cleanup |
| `10-testing-validation.md` | Verification, real-car field tests, replay regression tests, and acceptance gates |
| `11-gap-inventory.md` | Explicit list of unimplemented, partial, or not-yet-polished features |
| `12-backend-mapping-video-position.md` | Backend mapping, live camera, and position streaming plan |
| `13-bak-hardware-code-audit.md` | Code-truth hardware capability audit from `bak\` |
| `14-src-bak-gap-matrix.md` | Current `src\` versus `bak\car` capability gap matrix and migration order |
| `15-text2action-architecture-refactor.md` | text2action integration boundary and staged architecture refactor strategy |
| `16-compute-mapping-topology.md` | Robot/backend/compute/mobile/Monitor topology and robot-vacuum-style mapping model |
| `17-voice-interaction-architecture.md` | Local/cloud voice interaction topology, wake/ASR/TTS, privacy, and acceptance |
| `18-event-driven-runtime-governance.md` | EventBus governance, command/result semantics, dispatcher policy, and trace contract |

## Operating principle

Do not start with a broad rewrite. First freeze boundaries, complete the missing car-side control loop, unify the action schema, then migrate semantic planning and productize the frontend/backend around the same task trace.
