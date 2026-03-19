# 开发流程规范：Git Flow 分支策略

> **状态**: ✅ 生效  
> **创建**: 2025/01  
> **关联**: doc/GitWorkflow.md

---

## 1. 概述

本次系统升级涉及 14 个任务模块（4 个 Phase），所有开发工作必须遵循 Git Flow 规范，在功能分支上进行开发，最后合并到 `develop`。

---

## 2. 分支规划

### 2.1 Phase 1 — 机器人端通信层 + 本地 AI

| 任务 | 分支名 | 说明 |
|------|--------|------|
| T1: MQTT 客户端 | `feature/mqtt-client` | 新建 mqtt_client 子模块 |
| T2: WS 流客户端 | `feature/ws-streamer` | 新建 ws_streamer 子模块 |
| T3: SLAM 精简 | `feature/slam-remote-mode` | 修改 SLAM 支持远程模式 |
| T4: Ollama Provider | `feature/ollama-provider` | 新建本地 LLM Provider |
| T5: 混合语义 | `feature/hybrid-semantic` | 三级语义理解策略 |

### 2.2 Phase 2 — 服务器端后端

| 任务 | 分支名 | 说明 |
|------|--------|------|
| T6: 后端骨架 | `feature/backend-skeleton` | 全新 FastAPI 后端结构 |
| T7: 后端核心 | `feature/backend-core` | 核心功能实现 |
| T8: 后端 API | `feature/backend-api` | 完整 API 端点 |

### 2.3 Phase 3 — 统一前端

| 任务 | 分支名 | 说明 |
|------|--------|------|
| T9: 前端重构 | `feature/frontend-refactor` | Vue 3 平台无关重构 |
| T10: 前端页面 | `feature/frontend-pages` | 核心页面实现 |
| T15: 前端对话 | `feature/frontend-conversation` | 智能对话界面 |

### 2.4 Phase 4 — 清理文档

| 任务 | 分支名 | 说明 |
|------|--------|------|
| T11: 清理 | `feature/cleanup-legacy` | 旧代码清理 |
| T12: 文档 | `feature/docs-update` | 文档全面更新 |
| T13: Docker | `feature/docker-update` | 容器化更新 |

---

## 3. 工作流程

### 3.1 功能开发流程

```
1. 从 develop 创建功能分支
   git checkout develop
   git checkout -b feature/mqtt-client

2. 在功能分支上开发、提交
   git add .
   git commit -m "feat(mqtt): implement MQTT client submodule"

3. 完成后合并回 develop
   git checkout develop
   git merge --no-ff feature/mqtt-client
   git branch -d feature/mqtt-client

4. 推送 develop
   git push origin develop
```

### 3.2 可并行开发的分支

Phase 1 中以下分支无依赖关系，可并行开发：
- `feature/mqtt-client` (T1)
- `feature/ws-streamer` (T2)
- `feature/ollama-provider` (T4)

完成后再开发：
- `feature/slam-remote-mode` (T3) — 依赖 T2
- `feature/hybrid-semantic` (T5) — 依赖 T4

### 3.3 提交规范

遵循 Conventional Commits：
```
feat(mqtt): implement MQTT client with auto-reconnect
fix(slam): correct remote mode scan serialization
docs(api): add backend API endpoint documentation
refactor(frontend): extract platform-aware components
chore(deps): add paho-mqtt and ollama dependencies
```

### 3.4 版本规划

| 版本 | 包含 Phase | 说明 |
|------|-----------|------|
| v1.1.0 | Phase 1 | 机器人端通信 + 本地 AI |
| v1.2.0 | Phase 2 | 服务器后端 |
| v1.3.0 | Phase 3 | 统一前端 |
| v1.4.0 | Phase 4 | 清理 + 文档 |

每个版本通过 `release/*` 分支发布到 `main`。
