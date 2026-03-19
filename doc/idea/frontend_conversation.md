# 前端智能对话系统

> **状态**: 已实现 (v1.2.0)  
> **创建**: 2025/01  
> **更新**: 2026/03/19  
> **关联**: system_upgrade_plan.md (T9, T10)

---

## 实现状态

| 功能 | 状态 | 说明 |
|------|------|------|
| 文字对话 | ✅ 已实现 | POST /api/conversation/chat |
| 语音对话 (Base64) | ✅ 已实现 | POST /api/conversation/voice |
| 语音对话 (文件上传) | ✅ 已实现 | POST /api/conversation/voice/upload |
| 对话历史 | ✅ 已实现 | GET/DELETE /api/conversation/history |
| WebSocket 实时通道 | ✅ 已实现 | WS /ws/conversation/{device_id} |
| 前端录音 | ✅ 已实现 | Web Audio API + MediaRecorder |
| 前端 TTS 播报 | ✅ 已实现 | 浏览器 SpeechSynthesis API |
| 工作流编排 | ✅ 已实现 | LLM 多步骤指令解析 |
| 快捷命令 | ⬚ 待实现 | 常用指令一键发送面板 |
| VAD 自动检测 | ⬚ 待实现 | 语音活动检测，自动开始/停止录音 |

---

## 1. 概述

前端控制台需要集成智能对话功能，用户可通过**文字**或**语音**与系统交互。对话由**在线 LLM** 处理，理解用户意图后生成**工作流编排指令**，下发给目标设备（车/狗）执行。

---

## 2. 架构

```
[Browser]                        [Server Backend]              [Robot]
┌──────────────┐    REST/WS      ┌─────────────────┐   MQTT    ┌──────────┐
│ 对话输入       │───────────────→ │ Conversation    │─────────→ │ 接收指令   │
│ (文字/语音)    │                │ Engine          │          │ 执行动作   │
│              │                │                 │          │ 反馈状态   │
│ 对话展示       │←───────────────│ - LLM Provider  │←─────────│          │
│ (流式/TTS)    │    WS          │ - Workflow       │   MQTT   │          │
│              │                │ - Command Builder│          │          │
└──────────────┘                └─────────────────┘          └──────────┘
```

---

## 3. 前端对话界面

### 3.1 文字对话

- 聊天窗口组件 (`ChatPanel.vue`)
- 支持 Markdown 渲染（代码块、列表、表格）
- 流式输出（SSE/WebSocket 逐字显示）
- 消息历史（本地 + 后端存储）
- 快捷命令面板（常用指令一键发送）
- 设备选择器（选择目标车/狗）

### 3.2 语音对话

- 浏览器端语音采集（Web Audio API / MediaRecorder）
- 语音发送到后端 → ASR 转文字 → LLM 处理
- LLM 回复 → TTS 合成 → 音频流回放
- 可选：浏览器端 Web Speech API（降低后端压力）
- 语音活动检测（VAD）— 自动开始/停止录音
- 唤醒词支持（可选，浏览器端实现或手动按钮触发）

### 3.3 对话模式

| 模式 | 说明 | 适用场景 |
|------|------|----------|
| 问答模式 | 用户提问，LLM 回答 | 查询设备状态、系统信息 |
| 指令模式 | 用户下达命令，LLM 解析 → 执行 | 控制设备、配置参数 |
| 工作流模式 | 用户描述复杂任务，LLM 编排多步骤 | "建图后导航到充电站" |

---

## 4. 后端对话引擎

### 4.1 Conversation Engine

新增 `backend/conversation/` 模块：

```
backend/conversation/
├── engine.py              # 对话引擎主逻辑
├── llm_client.py          # 在线 LLM 调用 (OpenAI 兼容)
├── workflow_planner.py    # 工作流编排器
├── command_builder.py     # 指令构建器 (意图 → MQTT 指令)
├── context_manager.py     # 对话上下文管理
├── schemas.py             # 请求/响应模型
└── router.py              # /api/conversation/
```

### 4.2 LLM 配置

```json
{
  "conversation": {
    "provider": "openai_compatible",
    "base_url": "https://api.openai.com/v1",
    "api_key": "${OPENAI_API_KEY}",
    "model": "gpt-4o-mini",
    "max_tokens": 1024,
    "temperature": 0.7,
    "system_prompt": "你是 AC_FS32 机器人控制助手..."
  }
}
```

### 4.3 工作流编排

LLM 输出结构化 JSON，工作流编排器解析并按序执行：

```json
{
  "intent": "map_and_navigate",
  "steps": [
    {"action": "start_mapping", "device_id": "car-001", "params": {}},
    {"action": "wait_condition", "condition": "mapping_complete", "timeout": 300},
    {"action": "navigate_to", "device_id": "car-001", "params": {"x": 5.0, "y": 3.0}}
  ],
  "response": "好的，我将先让小车建立环境地图，完成后导航到指定位置。"
}
```

### 4.4 指令下发流程

```
用户输入 → LLM 理解 → 意图分类
                          ├→ 查询类: 直接返回文字回答
                          ├→ 单指令类: 构建 MQTT 命令 → 发送 → 等待反馈
                          └→ 工作流类: 编排多步骤 → 逐步执行 → 实时反馈进度
```

---

## 5. API 端点

```
POST   /api/conversation/chat           → 文字对话 (支持流式 SSE)
POST   /api/conversation/voice          → 语音对话 (音频上传 → 文字回复)
POST   /api/conversation/voice/stream   → 语音对话 (音频上传 → 音频回复)
GET    /api/conversation/history         → 对话历史
DELETE /api/conversation/history         → 清空历史
WS     /ws/conversation/{device_id}      → 实时对话 WebSocket
```

---

## 6. 安全考虑

- 所有对话 API 需要 JWT 认证
- LLM 系统提示词限制可执行动作范围
- 危险操作需要二次确认（如"删除所有地图"）
- 速率限制：防止 LLM API 滥用
- 敏感信息过滤：不泄露系统内部路径/密钥

---

## 7. 前端组件清单

| 组件 | 说明 |
|------|------|
| `ChatPanel.vue` | 对话主面板（消息列表 + 输入框） |
| `ChatMessage.vue` | 单条消息组件（用户/AI/系统） |
| `VoiceButton.vue` | 语音录制按钮（按住说话/点击切换） |
| `WorkflowProgress.vue` | 工作流执行进度展示 |
| `QuickCommands.vue` | 快捷命令面板 |
| `DeviceSelector.vue` | 设备选择下拉 |
