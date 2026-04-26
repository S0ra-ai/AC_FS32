# 08 - Mobile User Frontend

## Product role

The user frontend is for ordinary users. It should not expose raw EventBus, StateStore, stack traces, or debug controls.

## Required pages

| Page | Required features |
|---|---|
| Home | current task, voice/text command entry, selected device status, video/map summary cards, quick actions |
| Devices | bind/create/select device, status, permission label |
| Conversation | text/voice input, assistant response, task cards, confirmation cards |
| Task detail | plan summary, step timeline, status, failure reason, retry/abort |
| Map | backend-built occupancy map, robot pose, route, navigation point, room/space labels, safety zones |
| Camera | live camera view, connection status, snapshot, quality/FPS switch |
| Control | simplified manual controls, pause/stop task, return/dock-style action when supported, common modes |
| Settings | account, device preferences, voice/audio settings, privacy |

## Onboarding and binding UX

1. First use connects the phone to the car hotspot/local setup page.
2. The local setup page configures the car network first.
3. After the car reaches the cloud/backend, it generates or displays a pairing code for binding to the cloud account.
4. Unbound devices can enter pairing directly; already-bound transfer/rebind requires physical confirmation on the car.
5. The first successful binder becomes administrator/owner.
6. Binding failures show clear reason and recovery steps, including retry, network check, expired code, duplicate binding, and permission failures.
7. Transfer/unbind: administrator can unbind, but ownership transfer or rebind requires physical confirmation on the car.

## Conversation UX

For fuzzy commands, show:

1. what the system understood
2. candidate choices when the command is ambiguous
3. risk confirmation if needed
4. live progress in simple human language
5. final result or failure reason

Example:

```text
User: "Go around the obstacle and return to the starting point."
App:
  - I will map nearby obstacles.
  - I will plan a safe path around the obstacle.
  - I will return to the saved start pose.
  - Please confirm movement in current area.
```

Ordinary user pages stay minimal:

1. Do not expose full Plan JSON, raw action parameters, LLM prompts, EventBus traces, or module logs.
2. Show a simple task card: current step, progress, waiting-for-confirmation, paused, failed, or completed.
3. Show candidate plans as user-friendly choices when the backend cannot choose safely.
4. Full workflow graph/debugger belongs in Monitor.
5. If local/offline parsing cannot understand a command, show a clear "needs online/enhanced understanding" message plus supported command suggestions.
6. A stronger planning option can be shown only when an installed larger local model or online backend route is available.
7. Product wording should be "标准理解", "增强理解", and "在线增强"; do not show raw model names such as 0.5B/1.5B to ordinary users.
8. Administrators can view the current model/planning mode and switch allowed modes; ordinary users see only the current capability state and approved upgrade prompts.
9. Ambiguous commands show at most 3 candidate plans.
10. Ask clarification only when required information or safety-critical parameters are missing; otherwise show candidate plans.
11. Candidate cards show friendly summary, risk, and expected steps, not raw action parameters.
12. Local/online understanding mode is shown as a subtle badge.
13. Action result cards must distinguish command-channel `accepted` from robot execution success. `accepted` means sent or accepted, waiting for robot result, not completed.
14. User-facing action controls must call backend control APIs with shared Action Registry ops such as `move.forward`, `move.stop`, `mapping.start`, and `peripheral.rgb`; old ad hoc payloads such as `{type: "mapping"}` are not valid product commands.

## Home and command input UX

1. Home is task-first with camera/map/device state as cards.
2. Voice and text command entries have equal priority in the mobile web UI.
3. Web voice input uses a WeChat-like press-and-hold interaction.
4. Car-side voice keeps the wake-word flow.
5. Low-confidence ASR shows editable recognized text before semantic planning.
6. Home status priority is task, safety/abnormal state, battery, connection, then map/camera.

## Confirmation cards

Show confirmation when:

1. movement distance/speed is above safe default
2. target is ambiguous
3. map/localization quality is low
4. action affects hardware state
5. user role requires confirmation
6. a cloud/mobile web task command will move the robot
7. map activation or map deletion is requested
8. privacy/camera-sensitive actions are requested
9. permission changes are requested

Default timeout behavior: cancel, not execute.

Confirmation timeout is 30 seconds.

## Control UX

1. Cloud/mobile web can start task-level commands, including motion tasks, after confirmation.
2. Continuous manual teleoperation is not cloud-first. It requires same-network connection to the car and explicit permission.
3. Same-network manual teleoperation is available only to administrators and explicitly granted family members.
4. Same-network manual teleoperation must show connection/heartbeat state and stop within 2 seconds of heartbeat loss.
5. Monitor and physical gamepad are debugging/development tools, not ordinary user controls.

During active tasks, users can pause task, stop movement, cancel task, and return near start where supported.

Implementation progress:

1. Device detail and map pages now route UI controls through frontend shared-action helpers instead of old ad hoc command payloads.
2. Conversation action cards now show command-channel result states and avoid treating already-sent backend actions as clickable success actions.
3. Frontend API helpers now expose `/api/control/actions`, product-level `sendAction`, drive-direction mapping, mapping controls, LED/RGB, stop, and IMU calibration wrappers.
4. Device detail now connects to device-level WebSocket `/ws/monitor/{device_id}` and shows the latest robot-side `action_result` instead of relying only on backend send acceptance.

## Map UX

First MVP:

1. Canvas2D occupancy grid renderer.
2. Robot pose marker.
3. Planned path polyline.
4. Room/space region display backed by real backend segmentation suggestions and user-confirmed map annotations.
5. Backend suggests connected spaces/rooms, but regions do not become product navigation targets until the user confirms them.
6. Simple naming flow with common presets plus custom names.
7. Irregular space selection should use connected-area selection first, with a lightweight brush/eraser correction tool where needed; do not assume rectangular rooms.
8. Navigation by space name plus target point is allowed only after user confirmation and car-side validation.
9. Unnamed or unconfirmed spaces trigger a clarification/confirmation card instead of silent execution.
10. Obstacle/safety warning overlay.
11. Simple no-go-zone creation for ordinary users.
12. Map/pose stream connection status.
13. No-go/region editing uses connected-area plus lightweight brush flow.
14. Map edits support undo and redo before save.
15. Stale annotations remain visible but disabled, with a reason such as map version changed or re-confirmation required.

Later:

1. Layer controls.
2. Historical tracks.
3. Named locations.
4. Advanced no-go-zone boundaries and area merge/split tools.
5. Backend-assisted room segmentation review and correction.

## Space/room annotation UX

Confirmed direction:

1. Backend provides suggested connected areas/rooms from the real built map.
2. User must confirm a suggested area before it becomes an addressable space.
3. User can name spaces with preset common names plus custom names.
4. User can refine irregular spaces with connected-region selection and brush correction.
5. The saved annotation becomes part of the map version metadata and must be synchronized to the car-side cache.
6. User commands such as "go to the living room" resolve through confirmed space names first.
7. Commands that combine a space and a target point must show a confirmation card before execution.
8. The user frontend must not draw mock rooms or treat unconfirmed backend suggestions as real navigation targets.

## Map lifecycle UX

1. First mapping is autonomous exploration; user confirms save/activation after the car verifies localization. Low-quality map activation is blocked in ordinary user flow; Monitor can perform audited engineering override.
2. Room/space suggestions appear after a map is saved; user can confirm and name spaces later.
3. User can confirm/name suggested areas and add simple no-go zones with lightweight brush/eraser editing in the first version.
4. Dynamic obstacles and offline environment changes appear as temporary obstacle-layer warnings first.
5. Repeated stable environment changes can produce a map update suggestion, but updating the saved map requires user confirmation.
6. During autonomous exploration, user sees progress, discovered area, hazard/no-go hints, and return-to-start status.
7. User does not need to supervise continuously, but a stop/cancel control remains available.
8. If exploration fails in one area, the app should explain that the robot narrowed the exploration area and continued, or that it needs user help if recovery fails.

## Failure recovery and notification UX

1. Motion failure safe-stops first, then offers retry, alternative plan, return near start, or end task.
2. Stuck or unreachable target states explain the reason and offer alternative target, replan, or return.
3. Low battery warns first, then recommends return or stop. Risky continue requires confirmation.
4. Offline devices show last known state and timestamp, and dangerous controls are disabled.
5. MVP notifications are in-app first; push notifications are later work.
6. Ordinary users see failure summaries; administrators and Monitor can see detailed failure records.

## Privacy and data retention UX

1. Product mode does not retain raw LiDAR/pose/camera streams by default.
2. Development mode may retain raw replay data, but it must be clearly labeled as development/replay data.
3. If cloud upload is enabled by an administrator/device setting, every cloud mapping session still shows a visible notice.
4. Revoking cloud upload should stop new cloud sessions and keep LAN/local behavior available where possible.

## Voice UX

1. Mobile web voice uses push-to-talk and cloud ASR.
2. Voice and text command entries have equal priority in the mobile web UI.
3. Web voice input uses a WeChat-like press-and-hold interaction.
4. Show ASR text before execution when confidence is low, and allow editing before planning.
5. Show a subtle local/online understanding badge.
6. Stream plan/task progress.
7. Provide stop/abort button during execution.
8. Cloud audio upload is controlled by device setting and visible per-session notice.
9. Web UI shows listening, uploading, and understanding indicators.

## Camera UX

1. User frontend must provide a cloud/backend remote live camera view for the selected car in the first product version.
2. First implementation uses backend-relayed MJPEG at 640x480/10fps to close the cloud viewing loop. WebRTC is not planned for the current roadmap.
3. User can take snapshots and switch safe quality/FPS presets.
4. Debug overlays such as detections, navigation vectors, and internal diagnostics belong in Monitor first.
5. User frontend may later expose safe overlays such as obstacle warning or current navigation target.
6. Camera viewing: administrators can view by default; family members require explicit grant; guest is not in MVP.
7. Snapshot/recording: administrators can take snapshots in MVP; video recording is not included in MVP.
8. Camera view shows active viewer indicator with viewer count/role.
9. Administrator snapshots require confirmation and audit logging.
10. Camera unavailable state shows reason, retry action, last-frame timestamp, and connection status.

## Connectivity UX

1. First user product version is cloud/backend viewing, not phone-to-car LAN/hotspot.
2. The phone should see camera, map, pose, task state, and device status through the backend/cloud path.
3. The UI must clearly label the current connection path: cloud/backend, LAN/dev, car-local, replay, or debug.
4. Car-local or phone-hotspot viewing can be added later for offline/local-debug scenarios, but it is not the first user-facing requirement.
5. Map, pose, device state, task trace, stream health, and action results use backend WebSocket.

## Layout direction

The user interface should be direct and product-like, not AI-demo-like:

1. Home should be task-first: current task and voice/text command entry in the center, with video and map shown as compact status cards.
2. Avoid showing raw planner/debug internals on user pages.
3. Device detail should show status overview first, then video/map tabs, then task controls.
4. Use a DJI/robot-vacuum-like product style: direct camera view, lightweight status overlays, few primary actions, and no AI-demo framing.
5. Replace industrial-style emergency stop with product-level safety controls: pause task, stop movement, cancel task, return/dock-style action when supported.
6. Keep stop/pause controls fixed on task/control surfaces during active motion, but do not force a global red emergency button on every ordinary user page.
7. Keep advanced reasoning, event traces, manual relocalization, and raw diagnostics in Monitor.

## Sharing, permission, and accessibility UX

1. Family member authorization uses permission presets plus custom switches.
2. Permission dimensions are separated into camera viewing, task commands, map editing, and same-network manual control.
3. Permission denied states explain the missing permission and let the user request access from an administrator.
4. Mobile layout is portrait-first and responsive for landscape/tablet where practical.
5. Touch targets should be large enough for mobile use, with Chinese-first wording.
6. Important states must use text plus visual style, not color alone.
7. Ordinary user desktop web is compatible but not the primary optimization target.

## Frontend implementation priorities

1. Connect conversation WebSocket/task stream with simplified user-facing task state.
2. Add task timeline component.
3. Add action/confirmation card component.
4. Add task-first Home layout with voice/text command entry and compact camera/map cards.
5. Add live camera view component using MJPEG first.
6. Add MapRenderer component with pose, path, room/space labels, and irregular-region annotation support.
7. Add real-time device state/pose store.
8. Add device detail status overview plus video/map tabs.
9. Complete device binding/creation UI.
10. Add candidate-plan selection UI for ambiguous semantic commands.
11. Add user-facing local/offline parse failure state and enhanced-understanding entry.
12. Add administrator model/planning mode settings that display current mode and available approved modes.
13. Complete admin/teacher dashboards after core robot task UX works.
