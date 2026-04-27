'''
:brief 统一 WebSocket 协议常量与心跳工具
:desc 为后端 WebSocket 端点提供统一 close code、app-level ping/pong 与空闲超时处理。

:author AC_FS32
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief BE-04 初版
'''

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

WS_HEARTBEAT_INTERVAL_SECONDS = 30.0
WS_IDLE_TIMEOUT_SECONDS = 60.0

WS_CLOSE_AUTH_REQUIRED = 4000
WS_CLOSE_AUTH_INVALID = 4001
WS_CLOSE_AUTH_FORBIDDEN = 4002
WS_CLOSE_IDLE_TIMEOUT = 4408

AUTH_NO_RECONNECT_CLOSE_CODES = {
    WS_CLOSE_AUTH_REQUIRED,
    WS_CLOSE_AUTH_INVALID,
    WS_CLOSE_AUTH_FORBIDDEN,
}


class WebSocketIdleTimeout(Exception):
    '''WebSocket 连接超过空闲阈值。'''


def now_ms() -> int:
    ''':brief 返回当前 Unix 毫秒时间戳'''
    return int(time.time() * 1000)


def make_ping() -> dict[str, Any]:
    ''':brief 构造服务端 app-level ping 消息'''
    return {"type": "ping", "timestamp": now_ms()}


def make_pong(timestamp: int | None = None) -> dict[str, Any]:
    ''':brief 构造 app-level pong 消息'''
    return {"type": "pong", "timestamp": timestamp or now_ms()}


def make_error(code: int | str, message: str, *, retryable: bool = False) -> dict[str, Any]:
    ''':brief 构造结构化 WebSocket 错误消息'''
    return {"type": "error", "code": code, "message": message, "error": message, "retryable": retryable}


def parse_json_text(raw: str) -> dict[str, Any] | None:
    ''':brief 尝试解析文本 JSON 对象'''
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def is_heartbeat_message(data: dict[str, Any] | None) -> bool:
    ''':brief 判断是否为 ping/pong 心跳消息'''
    if not data:
        return False
    msg_type = data.get("type")
    command = data.get("command")
    return msg_type in {"ping", "pong"} or command in {"ping", "pong"}


async def respond_to_heartbeat(websocket: WebSocket, data: dict[str, Any] | None) -> bool:
    '''
    :brief 处理 app-level 心跳消息
    :return True 表示消息已被心跳逻辑消费
    '''
    if not data:
        return False
    msg_type = data.get("type")
    command = data.get("command")
    if msg_type == "ping" or command == "ping":
        await websocket.send_json(make_pong(data.get("timestamp")))
        return True
    if msg_type == "pong" or command == "pong":
        return True
    return False


async def close_with_error(websocket: WebSocket, code: int, reason: str, *, retryable: bool = False) -> None:
    ''':brief 发送结构化错误后关闭连接'''
    try:
        await websocket.send_json(make_error(code, reason, retryable=retryable))
    except Exception:
        pass
    try:
        await websocket.close(code=code, reason=reason)
    except Exception:
        pass


async def close_idle_timeout(websocket: WebSocket) -> None:
    ''':brief 以统一 idle timeout close code 关闭连接'''
    await close_with_error(websocket, WS_CLOSE_IDLE_TIMEOUT, "idle timeout", retryable=True)


async def receive_message_with_heartbeat(
    websocket: WebSocket,
    *,
    heartbeat_interval: float = WS_HEARTBEAT_INTERVAL_SECONDS,
    idle_timeout: float = WS_IDLE_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    '''
    :brief 接收原始 ASGI WebSocket 消息，并在空闲时发送 app-level ping
    :raises WebSocketIdleTimeout: 超过 idle_timeout 未收到任何客户端消息
    :raises WebSocketDisconnect: 客户端断开
    '''
    try:
        message = await asyncio.wait_for(websocket.receive(), timeout=heartbeat_interval)
    except asyncio.TimeoutError as exc:
        await websocket.send_json(make_ping())
        remaining = max(idle_timeout - heartbeat_interval, 1.0)
        try:
            message = await asyncio.wait_for(websocket.receive(), timeout=remaining)
        except asyncio.TimeoutError:
            await close_idle_timeout(websocket)
            raise WebSocketIdleTimeout("idle timeout") from exc

    if message.get("type") == "websocket.disconnect":
        raise WebSocketDisconnect(message.get("code", 1000))
    return message


async def receive_text_with_heartbeat(
    websocket: WebSocket,
    *,
    heartbeat_interval: float = WS_HEARTBEAT_INTERVAL_SECONDS,
    idle_timeout: float = WS_IDLE_TIMEOUT_SECONDS,
) -> str:
    '''
    :brief 接收文本消息，统一执行 app-level heartbeat/idle timeout
    :raises ValueError: 收到非文本消息
    '''
    message = await receive_message_with_heartbeat(
        websocket,
        heartbeat_interval=heartbeat_interval,
        idle_timeout=idle_timeout,
    )
    text = message.get("text")
    if text is None:
        raise ValueError("expected text websocket message")
    return text
