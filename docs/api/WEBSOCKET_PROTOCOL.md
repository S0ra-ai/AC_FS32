# 智巡 WebSocket 协议（BE-04）

## 统一策略

- 心跳：客户端每 **30s** 发送 `{"type":"ping","timestamp":...}`，服务端回复 `{"type":"pong","timestamp":...}`。
- 服务端兜底：若连接 **30s** 无入站消息，服务端发送 `{"type":"ping"}`；再约 **30s** 仍无入站消息则关闭。
- 空闲超时：服务端使用 close code **4408**，并尽量先发送 `{"type":"error","code":4408,"message":"idle timeout","retryable":true}`。
- 前端重连：网络异常、异常关闭、**4408** 均按指数退避 + jitter 重连；认证失败不重连。

## Close Codes

| Code | 含义 | 前端是否重连 |
|------|------|--------------|
| `4000` | 缺少认证信息 | 否 |
| `4001` | Token 无效或过期 | 否 |
| `4002` | 权限不足 | 否 |
| `4408` | idle timeout | 是 |
| `1006` / 网络异常 | 异常断开 | 是 |

## 消息格式

所有 JSON 文本消息都应携带 `type` 字段：

| type | 方向 | 字段 | 说明 |
|------|------|------|------|
| `ping` | 双向 | `timestamp?` | app-level 心跳探测 |
| `pong` | 双向 | `timestamp?` | app-level 心跳响应 |
| `error` | 服务端 → 客户端 | `code`, `message`, `error`, `retryable` | 结构化错误 |
| `event` | 服务端 → 客户端 | 业务字段 | 通用事件包络（如后续需要） |

历史兼容：服务端仍接受旧客户端发送的 `{"command":"ping"}` / `{"command":"pong"}`。

## 当前端点

| 路径 | 用途 | 心跳/超时 |
|------|------|-----------|
| `/ws` | 通用系统监控广播 | 统一策略 |
| `/ws/monitor/{device_id}` | 设备监控推送 | 统一策略 |
| `/ws/stream/{device_id}` | 机器人 LiDAR/相机上报（二进制 msgpack） | 统一 idle timeout，文本 ping/pong 兼容 |
| `/api/conversation/ws/{device_id}` | 实时对话 | 统一策略；认证失败用 `4000/4001` |
| `/ws/fitness` | BE-01 已废弃占位 | 握手后发送 deprecated 并关闭 |

## 前端实现

统一客户端位于 `frontend/src/utils/ReconnectingWS.ts`，旧入口 `frontend/src/utils/websocket.ts` 继续导出 `WebSocketManager`、`createMonitorWs()`、`createDeviceWs()`、`createFitnessWs()`，以保持现有页面调用不变。
