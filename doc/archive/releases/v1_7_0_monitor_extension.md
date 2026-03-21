# v1.7.0 监控系统扩展与前端重设计

## 背景

现有 Monitor 提供基础的 REST + WebSocket 监控，前端使用 Pico CSS 模板风格。
用户需要更强大的监控能力，包括事件流可视化、子模块控制、硬件状态面板，以及更专业的 UI。

## 需求

1. **事件发布优化**：选择事件类型后自动生成表单字段，无需手写 JSON
2. **事件流可视化**：实时看到每个事件的 publish → handler 调用链
3. **子模块控制**：在 UI 中启动/停止/重载子模块
4. **硬件状态面板**：展示摄像头、麦克风、扬声器、电机、LiDAR 的状态
5. **前端重设计**：深色工业风，专业机器人控制台风格

## 设计

### 后端扩展

- `GET /api/event_types`：扫描所有 Event 子类，返回类型名、模块、字段定义（名称、类型、默认值）
- `GET /api/hal`：读取 MainController 的 HAL 设备属性，返回各设备的可用性和配置
- `GET /api/modules`（增强）：通过 main_controller.submodules 返回模块运行状态和类名
- `POST /api/module/{start|stop}/{name}`：调用 submodule 的 start()/stop() 方法
- 实时事件推送：`_on_any_event` 捕获事件后立即通过 WebSocket 推送 `{type: "event", data: {...}}`
- 事件数据中附带 `handlers` 字段：列出会处理此事件的所有 handler 名

### 前端重设计

- **技术栈**：纯 HTML/CSS/JS，无构建步骤，适合 Pi 部署
- **风格**：深色工业风，背景 #0b1120，主色 #00d4ff (cyan)
- **字体**：JetBrains Mono（数据）+ Inter（UI）
- **布局**：左侧侧边栏导航 + 右侧内容区
- **6 个页面**：仪表盘、事件流、状态、模块、控制、硬件

### 配置变更

- `config/system.json` monitor.host 改为 `0.0.0.0`，允许局域网内其他设备访问

## 文件变更

- `src/core/MonitorAPI.py` — 新增 API 端点、实时推送、main_controller 引用
- `src/core/MainController.py` — 传递 self 给 MonitorAPI
- `src/web/index.html` — 完全重写
- `src/web/css/style.css` — 完全重写
- `src/web/js/app.js` — 完全重写
- `config/system.json` — host 改为 0.0.0.0
- `doc/idea/v1_7_0_monitor_extension.md` — 本文件
