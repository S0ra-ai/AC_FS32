# 17 - Voice Interaction Architecture

## Role

Voice is a primary interaction path for AC_FS32. The system supports both car-side local voice interaction and mobile web/cloud voice interaction.

## Confirmed topology

1. Car-side voice entry uses wake word as the primary interaction.
2. Mobile web voice uses push-to-talk and cloud ASR.
3. Car-side ASR is local-first with cloud fallback for low-confidence, complex, or online-enhanced cases.
4. Semantic routing uses local hot/safe commands plus cloud complex planning.
5. When cloud is unavailable, only local safe/common voice commands remain available and online-enhanced understanding is reported unavailable.
6. Robot emits voice session, transcript, semantic result, and task trace to backend; backend remains canonical for task/trace history.

## Wake and ASR

1. MVP wake word is "小车"; administrator-customized wake words are later work.
2. Wake feedback uses short tone/light plus concise TTS such as "我在听".
3. Recording ends by VAD silence or maximum duration.
4. Low-confidence ASR asks the user to repeat or confirms editable text before planning.
5. Cloud ASR triggers only for low-confidence, complex, or user-enabled online-enhanced cases.
6. False wake/no-command state exits after timeout with a short prompt.

## Semantic routing and confirmation

1. Local hot commands cover safety, common navigation, status, and mapping commands.
2. Cloud handles fuzzy, multi-step, scene/map/context commands.
3. Low and medium risk actions may use voice confirmation; high-risk actions require app/web confirmation.
4. Strong cancel words such as stop/cancel/do not/forget it interrupt confirmation or active tasks.
5. Motion commands are read back before voice confirmation.
6. Unsupported voice commands explain the unsupported reason and suggest supported phrases.

## TTS, multi-turn, and motion safety

1. TTS uses concise status prompts for key status, confirmation, and error feedback.
2. TTS playback pauses VAD/listening; barge-in or wake/cancel stops TTS playback.
3. Multi-turn context is short and task-bound: 15 seconds or current task context.
4. References such as "there" or "that room" are allowed only when recent context is clear.
5. While moving, safety commands such as stop, pause, cancel, and return are handled immediately; other commands are queued or require confirmation.
6. TTS output device, sample rate/resampling, volume, and quality must be configurable and pass Windows/Linux acceptance.

## Fixed prompts versus LLM responses

Voice feedback is not fully LLM-generated. It uses three layers:

1. Fixed templates for safety, system, privacy, errors, and confirmations.
2. Semi-templates for task progress and result summaries, using approved variables.
3. LLM-generated text only for explanations, polished wording, and candidate summaries.

Rules:

1. LLM output must not decide or phrase safety-critical control confirmation semantics.
2. Fixed voice prompts are stored in `config/voice_prompts.json`.
3. Prompts are Chinese-first with i18n reserved in the schema.
4. Templates accept whitelisted variables only, such as task, target, room, reason, duration, and battery state.
5. Voice prompts should be concise, with a default maximum of two short sentences.
6. Safety actions execute immediately. If the audio system is busy, ordinary safety prompts can be deferred or merged, but UI/light feedback is immediate.
7. Critical safety states such as emergency stop, collision danger, or severe low battery can interrupt current TTS.
8. Ordinary task progress speaks only major steps such as start, waiting for confirmation, completion, and failure.
9. Error prompts use a short reason plus next action.
10. Privacy prompts speak once per session and remain visible in UI.
11. Motion/navigation and map activation confirmations use fixed templates.

Initial fixed prompt categories:

1. `wake`: wake acknowledgement and listening state.
2. `timeout`: no speech, no confirmation, and multi-turn timeout.
3. `confirm`: low/medium-risk confirmation prompts.
4. `safety`: stop, pause, cancel, return, obstacle, and unsafe-state prompts.
5. `error`: ASR failure, planner failure, action failure, and TTS/audio failure prompts.
6. `unavailable`: cloud unavailable, unsupported action, missing capability, and degraded mode prompts.
7. `privacy`: cloud audio upload, camera active, snapshot, and permission prompts.
8. `task`: progress, completion, failure summary, retry, and next-action prompts.
9. `map`: map activation, stale map, localization failure, no-go zone, and room/space prompts.
10. `battery`: low voltage warning, return recommendation, and safe-stop prompts.

Suggested `config/voice_prompts.json` shape:

```json
{
  "_meta": {
    "version": "1.0.0",
    "module": "voice_prompts",
    "default_language": "zh-cn"
  },
  "settings": {
    "max_sentences": 2,
    "allowed_variables": ["task", "target", "room", "reason", "duration", "battery_state", "mode"]
  },
  "prompts": {
    "wake.listening": {
      "category": "wake",
      "priority": "normal",
      "text": "我在听。",
      "variables": []
    },
    "safety.stopped": {
      "category": "safety",
      "priority": "critical",
      "text": "已停止。",
      "variables": []
    }
  }
}
```

Prompt catalog acceptance:

1. Every prompt key has Chinese text.
2. Every variable is declared and belongs to the whitelist.
3. Missing variables fail validation instead of producing broken speech.
4. Prompt length is checked against the maximum sentence policy.
5. Safety, confirmation, privacy, unavailable, and error categories have snapshot tests.
6. Real TTS playback tests cover Windows and Linux audio output.

## Privacy and retention

1. Product mode does not store raw audio.
2. Voice transcripts are stored with task history and trace.
3. Cloud audio upload is controlled by device setting and visible per-session notice.
4. Car and web UI show listening, uploading, and understanding indicators.
5. Cloud voice sessions and privacy-sensitive actions are audited.

## Acceptance

Voice acceptance uses a balanced real-car gate:

1. Wake false positive/negative checks.
2. ASR latency and confidence checks.
3. End-to-end voice command latency checks.
4. TTS clarity checks.
5. Offline fallback checks.
6. Quiet, normal, noisy, and speaker/TTS or motor-running real-car scenarios.
7. Mock/fake audio cannot count as production voice acceptance success.
