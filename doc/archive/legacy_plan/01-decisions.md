# 01 - Decisions

## Confirmed decisions

| Area | Decision |
|---|---|
| text2action integration | Migrate selected core capabilities into AC_FS32 internal modules. Do not run it as a separate robot-side service. |
| Planner runtime | Edge-first hybrid: robot edge supports offline command parsing with text2action IntentRouter/MiniPlanner for common/local commands; backend handles complex, ambiguous, remote, or heavy planning. |
| Frontend strategy | Continue the current UniApp/Vue frontend and enhance it as the mobile-first user product. |
| Monitor strategy | Prefer a car-side lightweight telemetry/debug agent plus a developer-machine Monitor console. |
| Platform scope | Mainline focuses on the Ackermann car. Dog/puppy stays in `bak/legacy` as reference. |
| Confirmation | Driven by `ActionRegistry.risk_level`; user frontend shows mobile-friendly confirmation cards. |
| Backend scope | Design directly for multi-user, multi-device, and RBAC. |
| Execution safety | All cloud/backend plans must be validated and executed through robot-side registry/executor. |
| Mapping split | Backend performs map building; car keeps real-time localization, navigation, obstacle avoidance, hardware control, and safety. |
| First mapping MVP | Backend mapping plus user-side map, current position, and camera view. |
| Backend topology | Development starts with backend on the developer machine/LAN. Production should be edge-first and tolerate offline operation; cloud/backend sync is modular and not a permanent real-time dependency. |
| Camera view | User frontend shows live camera; Monitor can add debug overlays. |
| Local fallback | With a usable cached map/config, the car should run almost offline for local navigation, avoidance, voice/device logic, and safety. Only backend-dependent mapping sync, remote access, and cloud planning become unavailable. |
| Camera MVP protocol | Use backend/cloud-relayed MJPEG, target 640x480 at 10fps. WebRTC is not planned for the current roadmap. |
| Map stream protocol | Production target is hybrid: binary delta updates plus periodic full compressed snapshots, with REST/PNG fallback for compatibility. |
| Pose stream | Configurable, default 5Hz for user frontend and Monitor. |
| Stream retention | Development mode stores LiDAR/pose replay data; product mode does not store raw streams by default. |
| Map/pose feedback | Backend map and pose products should be returned to the car for navigation/local map use, but car-side safety arbitration remains authoritative. |
| Camera access | Device sharing permissions decide viewing rights; default viewer can view video but cannot control. |
| No mock production rule | Production features must use real data, real devices, and real backend contracts. Mock/fake/simulation data cannot be used to pass acceptance. |
| Monitor semantic debugging | Monitor can accept manually typed fuzzy user commands for debugging, but must run the real code path: registry, planner, validator, executor, state checks, and real result handling. |
| Map feedback runtime | Backend builds and distributes maps; the car caches accepted map versions and performs real-time localization, global/local planning, obstacle avoidance, and safety locally. |
| Backend latency policy | Backend map/pose latency should not make the car stop working after a usable map is cached. The car continues local safe operation and reports degraded/stale backend state. |
| Pose authority | Car-side local state is authoritative for real-time control; backend pose/map updates are accepted as bounded corrections or map version updates, never as direct real-time control. |
| Planning location | Car performs final global/local path validation and local avoidance using cached backend map; backend may provide route suggestions but car validates before use. |
| Relocalization UI | Monitor needs manual relocalization/debug controls; user frontend does not expose this initially. |
| User frontend layout | Home is task-first with voice/text command entry centered and video/map as status cards; device detail uses status overview, video/map tabs, and fixed task stop/pause controls during active motion. |
| User safety control | Ordinary user frontend should use robot-vacuum-style pause/stop/cancel/return controls instead of an always-visible industrial emergency-stop button. |
| User map interaction | Backend suggests connected room/space regions from real map data; user confirms, names, and corrects irregular areas before they become navigation targets. |
| Space navigation | User commands may target confirmed space names plus optional target points, but execution requires confirmation and final car-side validation. |
| Space cache authority | Confirmed space annotations are stored with map version metadata and cached on the car for local navigation; backend suggestions alone are not executable. |
| Initial mapping flow | First mapping is autonomous exploration; user confirms save/activation after car-side localization verification. |
| Exploration boundary | Use robot-vacuum-style frontier exploration from current/start pose; user does not need to draw an initial boundary. No-go zones and inferred hazards constrain exploration. |
| Exploration speed | Dynamic speed based on obstacle density, localization confidence, map quality, and recovery state. |
| Exploration supervision | Fully autonomous target; user sees progress/result and can stop, but does not need to supervise continuously. |
| Exploration completion | Exploration completes when frontier queue is empty, localization is stable, and the robot returns near the start/dock pose. |
| Exploration failure | Recoverable failure shrinks the exploration region and continues where safe. |
| Hazard handling | Unknown or uncertain hazards are treated as no-go in the first version. |
| Map activation gate | A map is usable for navigation only after car-side localization verification and user confirmation. |
| Room suggestion timing | Room/space suggestions are generated after map save; users can confirm and name them over time. |
| Offline map deltas | Offline environment changes update a temporary obstacle/avoidance layer, not the accepted global map. |
| Map change policy | Repeated stable changes create a map update suggestion; saved map changes require user confirmation. |
| No-go zones | First version supports simple user-side no-go zones; complex boundaries can move to Monitor later. |
| Semantic planning owner | Robot edge owns offline hot-command/local semantic parsing; backend owns complex semantic planning and candidate generation. Robot-side validator/executor remains final authority. |
| Edge planner tier | Raspberry Pi 5 8 GB default is IntentRouter plus 0.5B MiniPlanner. 1.5B local planning is optional, and backend planning is the online stronger fallback. |
| Edge planner UX | Router targets sub-100 ms. MiniPlanner is asynchronous, best-effort p50 under 2 seconds after warmup, and must never block motion/safety loops. |
| Model release | Development and production use the same approved model artifact versions. Models are prepared on a development machine, uploaded to COS with checksums/manifest, and downloaded by production install from COS. |
| Model channels | Use `dev`, `staging`, and `prod` model channels; default model installs with setup/upgrade, enhanced models are administrator-triggered. |
| Model rollback | Keep current and previous usable artifacts per tier; failed updates auto-rollback and administrators can manually switch. |
| User-facing model names | Do not expose raw model sizes as product wording. Use "标准理解", "增强理解", and "在线增强" for default local, stronger local, and backend/cloud planning. |
| Action coverage | Action Registry should cover existing module capabilities as completely as practical; unsupported/unavailable actions must be explicit and never mocked. |
| Workflow visibility | User frontend shows simplified task state and candidate choices; Monitor shows the complete plan/action/debug chain. |
| Monitor workflow debugging | Monitor can run, pause, and single-step real workflow execution like a debugger, while real motion still goes through operator permission and safety gates. |
| Ambiguous command policy | Backend returns candidate plans and waits for user choice instead of executing ambiguous commands silently. |
| Failure policy | Low-risk actions may retry by registry policy; motion failures safe-stop first and then ask the user/operator what to do next. |
| Deployment modules | Treat robot edge, product backend, user frontend, and Monitor as separate deployable modules. The current implementation can run on a developer machine first, but production boundaries should remain explicit. |
| Robot connection policy | Production should not require a permanent always-on long connection to the server. Robot-to-backend streams are session-based or sync-based and initiated by the robot when needed. |
| Monitor access | Monitor is a local engineering/debug tool first and should connect directly to the car-side Monitor service for现场调试. Remote proxy can be added later, but is not the first dependency. |
| User roles | Product roles are family-oriented: administrator, family member, and guest. |
| Multi-device scope | Data model and APIs should support multi-user and multi-device from the start. |
| Hardware capability rule | Hardware capabilities are accepted only when backed by `bak\` driver/launch/message/service/application code or later implemented code. No code means no production dependency. |
| Confirmed localization inputs | Plan localization as command-integrated odometry plus IMU/EKF plus LiDAR scan matching; true wheel encoder feedback is not confirmed by `bak\car`. |
| Confirmed hazards | LiDAR near-obstacle and depth camera inputs are code-backed. Dedicated cliff/drop, bumper/collision, ultrasonic/ToF, and motor-current stall sensors are not confirmed. |
| Confirmed motor feedback | Motor command exists, and PWM/bus servo state exists. DC motor current/encoder feedback is not confirmed; stuck detection must be inferred. |
| Battery feedback | Code confirms battery voltage, not calibrated percentage/SOC. Low-battery behavior starts with voltage thresholds. |
| Return target | First version returns near start pose. Charging dock homing is not confirmed by code and remains later work. |

## Recommended defaults

| Area | Recommendation |
|---|---|
| First Monitor transport | Direct local Monitor connection to the car-side service for现场调试; backend proxy/tunnel is a later remote-debug option. |
| First capability MVP | Real car plus cloud/backend viewing: build map, visualize map, show pose/camera remotely, set navigation goal, avoid obstacle, stop safely, show task trace. |
| First user product MVP | Login, bind/select device, task-first home, text/voice command, confirmation card, task timeline, device state, map display with room/space labels, camera view, pause/stop task controls. |
| First RBAC roles | `admin`, `family_member`, `guest`; add row-level device/family ownership checks before expanding roles. |
| First refactor target | Action definitions and plan trace, not HAL/controller internals. |
| First camera protocol | Backend/cloud-relayed MJPEG at 640x480/10fps for the first closed loop. WebRTC is not planned for the current roadmap. |
| Testing stance | Production acceptance must run against real car hardware and real backend services. Recorded real-data replay may support debugging/regression only, not replace acceptance. |
| Monitor execution safety | Monitor defaults to plan preview; real-car execution requires operator permission, fresh real-car state, visible stop/abort controls, and explicit UI confirmation for motion/high-risk actions. |
| First semantic command runtime | Robot local router/MiniPlanner plus backend planner, both feeding the same robot-side validator/executor; user-facing UI is minimal, Monitor is the full workflow debugger. |
| First model artifact | Default production local semantic model is 0.5B GGUF; 1.5B is an optional stronger tier when resources and artifact installation allow. |
| First model release flow | Prepare on development machine -> verify checksums -> upload COS -> publish manifest -> install/upgrade script downloads default model -> admin can install enhanced tier. |

## Open decisions before implementation

1. Exact map versioning, correction thresholds, localization-verification thresholds, and stale-map degradation parameters.
2. Exact room/space region schema and backend segmentation algorithm.
3. Whether product backend should persist every robot event or only normalized task/telemetry events.
4. Whether loop closure should be implemented as lightweight ICP-lite first or deferred to an external SLAM stack.
5. Whether Monitor console remains static `src/web` first or is later extracted into a richer standalone dev app.
