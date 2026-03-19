# v1.2.1 系统收尾与前后端对接修复

> **状态**: ✅ 已完成  
> **创建**: 2026/03/19  
> **版本**: v1.2.1  
> **关联**: backend_api.md, frontend_conversation.md

---

## 1. 概述

v1.2.0 功能补全后，全面审计发现以下问题：
- 前后端 API 路径不一致（WebSocket、地图加载）
- 后端缺少系统配置端点（前端 SettingsView 依赖）
- 前端部分页面使用裸 axios 而非统一 API 层
- 依赖管理需适配 aarch64 平台（mediapipe 无 wheel）
- 文档状态字段不完整

---

## 2. 依赖与部署

### 2.1 pyproject.toml 依赖策略

| 问题 | 方案 |
|------|------|
| mediapipe 在 aarch64 无 wheel | PEP 508 平台标记：`platform_machine != 'aarch64'` |
| whisper/piper-tts 被移到可选组 | 回归硬依赖（机器人端要完整安装） |
| opencv-python GUI 依赖 | 保持 opencv-python-headless（机器人无显示器） |

目标：`uv sync` 一步到位完整部署，aarch64 自动跳过 mediapipe。

### 2.2 uv.lock 同步

修改 pyproject.toml 后重新运行 `uv lock`。

---

## 3. 后端补全

### 3.1 系统配置端点 — P0

前端 SettingsView / DashboardView 调用但后端不存在：

| 端点 | 用途 |
|------|------|
| `GET /api/system/status` | 系统状态（MQTT 连接、在线设备数、版本号） |
| `GET /api/system/config` | 系统配置读取（MQTT、LLM、平台参数） |
| `PUT /api/system/config` | 系统配置更新 |

实现：创建 `backend/system/router.py`，在 `main.py` 中注册。

### 3.2 会话路由初始化

确认 `conversation/router.py` 的 `init_router()` 在 main.py 中被正确调用，
`_engine` 和 `_mqtt_bridge` 非 None。

---

## 4. 前端修复

### 4.1 API 路径不一致 — P0

| 前端调用 | 后端实际 | 修复 |
|----------|----------|------|
| `/ws/devices/{id}/telemetry` | `/ws/monitor/{device_id}` | 修改 DeviceDetailView.vue |
| MapView 用 `getSystemStatus()` 加载地图列表 | 应调 `/api/maps/` | 修改 MapView.vue |

### 4.2 API 层统一 — P1

ConversationView.vue 使用裸 axios + 手动 Authorization header，应迁移到 `api/index.js`：

```javascript
// 需新增到 api/index.js:
chatConversation(message, deviceId)        → POST /api/conversation/chat
voiceUpload(file, deviceId)                → POST /api/conversation/voice/upload
getConversationHistory(conversationId)     → GET  /api/conversation/history
clearConversationHistory(conversationId)   → DELETE /api/conversation/history
```

### 4.3 功能完善 — P2

| 页面 | 问题 | 修复 |
|------|------|------|
| DashboardView | `startMapping()` 是占位函数 | 对接 `/api/maps/{device_id}/start` |
| Router | 无 404 路由 | 添加 catch-all → 404 页面或跳转 Dashboard |

---

## 5. 文档更新

### 5.1 doc/idea/ 状态清理

| 文件 | 当前 | 目标 |
|------|------|------|
| system_upgrade_plan.md | ✅ 全部完成 | 标记「已归档」 |
| git_flow_development.md | 草案 | → 生效 |
| backend_api.md | 无状态字段 | 补「已实现」+ 新增 system 端点 |
| development_rules.md | 无状态字段 | 补「生效」 |

### 5.2 README.md

- 版本徽章 `1.0.0` → `1.2.1`
- 删除 ASCII 架构图（SVG 已存在）
- 安装说明：删除 `pip install -r requirements.txt`（文件不存在）
- 说明 mediapipe 在 aarch64 自动跳过
- 补 Roadmap 段落

### 5.3 backend_api.md 补充

新增 System 端点文档：
- `GET /api/system/status`
- `GET /api/system/config`
- `PUT /api/system/config`

---

## 6. 执行顺序

```
A. 依赖 (fix/aarch64-full-deps)
   A1 pyproject.toml → A2 uv.lock

B. 后端 (feature/backend-system-api)
   B1 system router → B2 conversation init check

C. 前端 (feature/frontend-polish)
   C1 WebSocket路径 + C2 API层统一 + C3 MapView + C4 Dashboard + C5 404路由

D. 文档 (docs/v1.2.1-update)
   D1 doc/idea清理 + D2 README + D3 backend_api + D4 CHANGELOG
```
