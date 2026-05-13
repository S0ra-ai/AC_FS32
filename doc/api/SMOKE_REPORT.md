# BE-02 后端启动 Smoke 报告

- 生成时间: `2026-04-27T03:05:20.387752Z`
- OpenAPI paths: **73**, operations: **87**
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

跳过（路径参数 / 必填 query）: **18** 个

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

### 4.1 BE-04 WebSocket 契约

| 端点 | 检查 | 结果 | 备注 |
|------|------|------|------|
| `/ws` | ping_pong | ok | {'type': 'pong', 'timestamp': 123} |
| `/ws/monitor/test-device` | ping_pong | ok | {'type': 'pong', 'timestamp': 123} |
| `/api/conversation/ws/test-device` | auth_close_code | ok | 4000 |

## 5. 阻塞性问题

- 无

## 6. 修改 / 新增文件

- `backend/health.py` — 提供 `/health`, `/ready` 顶层探针
- `backend/main.py` — OpenAPI 元数据、health 路由与 BE-04 WebSocket 心跳接入
- `backend/ws/protocol.py` — BE-04 WebSocket close code、ping/pong、idle timeout 契约
- `backend/compute_worker.py` — BE-06 compute worker 队列处理、恢复与本地 artifact 生成
- `backend/mapping/router.py` — BE-06 job status / enqueue / cancel / artifact 查询端点
- `scripts/smoke/backend_startup.py` — BE-02 smoke + BE-04 WS 契约检查
- `scripts/smoke/compute_worker.py` — BE-06 worker API/产物/失败态 smoke
- `docs/api/SMOKE_REPORT.md` — 本报告（可重跑覆盖）
- `docs/api/COMPUTE_WORKER.md` — BE-06 worker 启动、配置与 API 契约

## 7. 未解决项 / TODO

- 含路径参数 / 必填 query 的 GET 端点未自动覆盖，需后续业务级测试补齐
- POST/PUT/DELETE 端点未在 smoke 中调用（避免副作用）