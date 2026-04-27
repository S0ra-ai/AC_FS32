# BE-02 后端启动 Smoke 报告

- 生成时间: `2026-04-27T01:00:06.083593Z`
- OpenAPI paths: **70**, operations: **83**
- GET 500 数量: **0**
- 阻塞性问题: **0**

## 1. 基础端点

| 端点 | 状态码 |
|------|--------|
| `/health` | 200 |
| `/ready` | 200 |
| `/docs` | 200 |
| `/openapi.json` | 200 |
| `/api/health` | 200 |

## 2. GET 端点状态分布

| status_code | 数量 |
|-------------|------|
| 200 | 3 |
| 401 | 22 |

跳过（路径参数 / 必填 query）: **16** 个

## 3. Deprecated 路由验证 (BE-01)

| 路径 | 状态码 | Sunset | Deprecation |
|------|--------|--------|-------------|
| `/api/fitness/anything` | 410 | Wed, 27 May 2026 00:00:00 GMT | true |
| `/api/teacher/anything` | 410 | Wed, 27 May 2026 00:00:00 GMT | true |
| `/api/fitness/` | 410 | Wed, 27 May 2026 00:00:00 GMT | true |
| `/api/teacher/` | 410 | Wed, 27 May 2026 00:00:00 GMT | true |

## 4. WebSocket 握手

| 端点 | 握手 | 备注 |
|------|------|------|
| `/ws` | ok |  |
| `/ws/fitness` | ok |  |
| `/ws/stream/test-device` | ok |  |
| `/ws/monitor/test-device` | ok |  |
| `/api/conversation/ws/test-device` | ok-then-closed | WebSocketDisconnect: |

## 5. 阻塞性问题

- 无

## 6. 修改 / 新增文件

- `backend/health.py` — 新增 `/health`, `/ready` 顶层探针
- `backend/main.py` — 完善 OpenAPI title/description/tags，挂载 health 路由
- `scripts/smoke/backend_startup.py` — 新增 BE-02 smoke 脚本
- `docs/api/SMOKE_REPORT.md` — 本报告（可重跑覆盖）

## 7. 未解决项 / TODO

- 含路径参数 / 必填 query 的 GET 端点未自动覆盖，需后续业务级测试补齐
- POST/PUT/DELETE 端点未在 smoke 中调用（避免副作用）