# 02 - Current Capability Audit

## Robot-side summary

| Capability | Status | Field risk |
|---|---|---|
| Navigation | Partial | Needs recovery, dynamic obstacles, and stuck/replan policy |
| SLAM/map building | Functional | No loop closure; drift accumulates in larger spaces |
| LiDAR obstacle avoidance | Functional | Reactive only; not integrated as dynamic planner input everywhere |
| Controller/motion | Mostly functional | No servo feedback loop; odometry assumes ideal Ackermann behavior |
| Debug runtime | Functional | 2D/debug runtime exists, but cannot be used as production acceptance evidence |
| Teleop/gamepad | Functional | Windows pygame and Linux inputs exist; hotplug/dropout resilience still needs tests |
| Perception fusion | Partial | LiDAR path usable; vision fusion is not end-to-end validated |
| Calibration | Functional | Manual and environment-specific; needs profile workflow |

Overall robot status: lab-ready for many scenarios, but not yet field-ready for robust autonomous navigation.

## Robot-side gaps to plan around

1. **Navigation recovery**
   - DWA/local planning can get stuck without a global replan policy.
   - Recovery behavior exists but needs structured stuck detection, retry limits, reverse/stop safety, and trace output.

2. **Dynamic obstacle integration**
   - Perception fusion and LiDAR avoidance are not fully connected to navigation as dynamic constraints.
   - Planner should consume fused obstacles and publish debug overlays.

3. **SLAM drift**
   - Current 2D occupancy grid is useful, but long runs can drift without loop closure or scan matching.
   - For the first field MVP, document limits and add map quality/status indicators.

4. **Servo and odometry feedback**
   - Controller assumes commands execute as expected.
   - Add feedback state and calibration profiles before relying on high-precision navigation.

5. **Debug runtime scope**
   - Current 2D/debug runtime can help UI/protocol development.
   - Do not treat debug runtime results as production readiness or real-car acceptance evidence.

## Backend summary

| Module | Status | Gap |
|---|---|---|
| Auth/RBAC | Core complete | Needs resource-level access checks |
| Devices | Core complete | Needs ownership/sharing UX and enforcement |
| Conversation | Core complete | WebSocket/token path and action trace need completion |
| Mapping/SLAM | Core complete | Needs real-time map push and frontend rendering |
| Control | Core complete | Small action set; lacks capability pre-check and action result feedback |
| Streaming | Partial | Lacks unified real-time telemetry push |
| Analytics | Core complete | Needs aggregation and dashboard charts |
| Fitness/teacher/admin | Partial product readiness | APIs exist; frontend UX incomplete |

## Frontend summary

| Area | Status | Gap |
|---|---|---|
| Login/register/settings | Mostly complete | Polish only |
| Devices | Partial | Missing creation/binding UX, real-time telemetry, map charts |
| Conversation | Partial | WebSocket, voice upload, action cards, task trace |
| Map | Incomplete | Needs grid/canvas renderer and live updates |
| Fitness | Partial | Needs real-time session tracking and pose/rep UI |
| Admin/teacher | Partial | Many pages are shells; charts and task builders missing |

## Duplication to remove

| Concern | Current duplicates |
|---|---|
| Move/stop/action definitions | Backend conversation command builder, robot `llm_agent.action_dispatcher`, WorkflowEngine configs |
| LLM action schema | Backend `AVAILABLE_ACTIONS`, robot JSON action registry, text2action registry |
| Execution result | Robot events and backend task messages are not a single feedback loop |
| Map processing | Robot-side SLAM and backend `slam_processor` overlap without a clear ownership contract |

## Immediate blockers

1. Product frontend cannot be considered complete until real-time telemetry, map rendering, and conversation task trace work.
2. Robot autonomous behavior cannot be considered field-ready until navigation recovery and dynamic obstacle inputs are wired and tested.
3. Semantic planning should not be expanded until action definitions and result feedback are unified.
