# 00 - Overview

## Problem

AC_FS32 already has a strong event-driven robot runtime, but the project has grown in several directions at once:

1. Robot-side control, perception, SLAM, navigation, teleop, voice, and Monitor are mixed into one large runtime profile.
2. Product backend and user frontend exist, but real-time task, map, telemetry, and action-feedback loops are incomplete.
3. Robot-side `llm_agent`, backend `conversation.workflow_planner`, and the external `E:\Project\text2action` project overlap in semantic planning responsibilities.
4. Existing car capabilities are not all field-ready. Navigation, dynamic obstacle handling, perception fusion, SLAM drift handling, and end-to-end validation need completion.

## Goal

Build a production-style architecture with four clearly separated surfaces:

1. **Robot edge runtime**: hardware, motion, safety, local perception, local cached map/config, plan execution, offline-capable operation, and a lightweight telemetry/debug agent.
2. **Product backend**: multi-user, multi-device, RBAC, conversation, task, backend map building, telemetry sync, and remote session orchestration.
3. **User frontend**: mobile-first app for ordinary users: devices, voice/text commands, task progress, map, confirmation, and status.
4. **Developer Monitor console**: engineering/debug surface with full state, events, logs, real-device gamepad diagnostics, semantic plan trace, workflow graph, and explicitly labeled debug tools.

## Non-goals

1. Do not directly copy `text2action` as an independent service running beside the robot runtime.
2. Do not let backend/cloud planning output bypass robot-side validation and safety gating.
3. Do not use Monitor as the ordinary user product interface.
4. Do not rewrite stable HAL/controller paths before adding tests and compatibility wrappers.
5. Do not bring puppy/dog control back into the mainline. Mainline focuses on the Ackermann car; dog remains legacy/reference under `bak`.

## Delivery waves

### Wave 0: Boundary freeze and plan split

Create this `.plan` set, document current gaps, and use it as the source of truth before implementation.

The explicit unfinished/partial feature list is maintained in `11-gap-inventory.md`.

### Wave 1: Car field-readiness baseline

Finish the missing car-side loop first: navigation recovery, dynamic obstacle input, backend map lifecycle, real-car validation, and safe stop semantics.

### Wave 2: Unified action registry and plan trace

Unify robot/backend action definitions, action result feedback, risk levels, platform capabilities, and trace events.

### Wave 3: text2action core migration

Migrate Plan DSL, ActionRegistry concepts, IntentRouter, Planner, Repair, and Watcher into AC_FS32 backend planning and robot execution modules that use AC_FS32 contracts.

### Wave 4: Monitor console and user product completion

Complete developer Monitor, product backend real-time streams/RBAC, and user mobile frontend with task/workflow visualization.

### Wave 5: Refactor and hardening

Split oversized modules, add profiles, improve tests, document deployment, and validate on Windows development plus real car hardware.
