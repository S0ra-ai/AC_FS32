# AC_FS32 嵌入式 Web 监控面板

> MonitorAPI 前端，纯静态 HTML/JS/CSS，由 FastAPI 静态文件服务提供

## 架构

```
src/web/
├── index.html          # SPA 入口，7 页面布局
├── css/
│   └── style.css       # Glassmorphic 设计系统 (~1200 行)
└── js/
    └── app.js          # 应用逻辑 (~850 行)
```

## 技术栈

| 项目 | 选型 | 说明 |
|------|------|------|
| 框架 | Vanilla JS | 嵌入式场景，保持轻量 |
| CSS | 手写 Glassmorphic | backdrop-filter + 自定义组件 |
| 字体 | Outfit + JetBrains Mono | Google Fonts CDN |
| 构建 | 无 | 直接由 FastAPI 静态服务 |

## 模块结构 (app.js)

```
app.js (IIFE)
├── Config          — WS_RECONNECT_BASE, MAX_EVENT_STREAM
├── State           — ws, lastData, eventTypes, eventStream, halData
├── Toast           — showToast(msg, type, duration) 通知系统
├── Confirm         — showConfirm(title, msg) Promise 确认框
├── WebSocket       — connectWebSocket() 指数退避重连 + 心跳
├── REST API        — fetchEventTypes, fetchHalStatus, publishEvent, moduleAction
├── Navigation      — nav-item click -> data-page 切换
├── Rendering       — renderSystemData -> 各页面渲染函数
│   ├── renderStreams         (Dashboard 流通道概览)
│   ├── renderDashEvents     (Dashboard 最近事件)
│   ├── renderSubscribers    (事件订阅关系)
│   ├── renderStates         (状态键值对，带搜索)
│   ├── renderStreamDetails  (Pipeline 流通道详情)
│   ├── renderDataBufferDetails (Pipeline DataBuffer)
│   ├── renderModulesGrid    (模块管理卡片)
│   └── renderHardware       (HAL 设备状态)
├── Event Stream    — onRealtimeEvent, appendEventToStream, buildEventDetail
├── Event Publisher  — renderEventTypeSelect, collectFormParams, 表单校验
├── Chassis Control — D-Pad (angular_speed), 速度滑块 (localStorage)
├── Peripherals     — 蜂鸣器/LED/RGB 按钮事件
├── Presets         — 紧急停止/跟随/追踪 快捷指令
├── Module Control  — moduleCtl (确认框 + toast) 
└── Utilities       — setText, setBar, formatTime, formatUptime, esc
```

## 数据流

```
初始化:
  connectWebSocket() -> WebSocket /ws -> 服务端 welcome
                     -> fetchEventTypes() -> GET /api/event_types
                     -> fetchHalStatus()  -> GET /api/hal

实时循环:
  WebSocket onmessage
    ├── type=system_data -> renderSystemData() (仪表盘/状态/模块/管线)
    ├── type=event       -> onRealtimeEvent() (事件流追加)
    ├── type=ping        -> 回复 pong (心跳)
    └── type=error       -> showToast() (错误通知)

用户交互:
  按钮点击 -> publishEvent()/moduleAction() -> POST /api/event|module
          -> Toast 通知结果
          -> 破坏性操作先 showConfirm()
```

## 主要变量

| 变量 | 类型 | 说明 |
|------|------|------|
| `ws` | WebSocket | WebSocket 连接对象 |
| `wsConnected` | bool | 连接状态 |
| `wsReconnectDelay` | number | 当前重连延迟 (指数退避) |
| `wsReconnectCount` | number | 重连次数 (UI 显示) |
| `lastData` | object | 最后收到的 system_data |
| `eventTypes` | array | 事件类型定义 (含字段) |
| `eventStream` | array | 实时事件流 (最多 500 条) |
| `halData` | object | HAL 硬件状态 |

## 安全注意事项

- 所有用户输入通过 `esc()` 函数转义 (XSS 防护)
- POST 请求需 Bearer Token 认证 (如后端启用 api_key, 当前前端未实现自动附加 Token, 需通过 URL 参数 `?key=` 或 API 工具携带)
- 表单校验: JSON 格式/数字类型在前端校验
- 破坏性操作 (模块 stop/reload, 紧急停止) 需确认对话框
