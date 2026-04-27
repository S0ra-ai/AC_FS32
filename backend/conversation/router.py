'''
:brief 对话模块路由
:desc 提供文本对话、历史管理和 WebSocket 实时对话（流式 chunk）接口。
     所有 HTTP 端点均需认证，user_id 从 JWT token 提取。

:author AC_FS32
:date 2026/03/19
:version 3.1.0
:history
    3.1.0 - 2026/03/21
        :brief WS handler 改用 chat_stream() 逐 chunk 推送
    3.0.0 - 2026/03/21
        :brief 所有端点强制认证 + user_id 从 JWT 取 + ownership 校验
    2.0.0 - 2026/03/21
        :brief 对话历史 DB 持久化 + 分页查询 + 会话列表
    1.1.0 - 2026/03/19
        :brief 新增语音对话端点（Base64 + 文件上传）
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from backend.auth.jwt_handler import get_current_user
from backend.database.models import User
from backend.ws.protocol import (
    WS_CLOSE_AUTH_INVALID,
    WS_CLOSE_AUTH_REQUIRED,
    WebSocketIdleTimeout,
    make_error,
    parse_json_text,
    receive_text_with_heartbeat,
    respond_to_heartbeat,
)
from .schemas import ChatRequest, ChatResponse, ConversationHistory, VoiceRequest

logger = logging.getLogger(__name__)

router = APIRouter()

# 模块级引用，由 init_router() 注入
_engine = None
_mqtt_bridge = None
_event_bus = None


def init_router(
    engine: Any,
    mqtt_bridge: Any,
    event_bus: Any = None,
    auth_dependency: Any = None,
) -> APIRouter:
    '''
    :brief 初始化路由并注入依赖
    :param engine: ConversationEngine 实例
    :param mqtt_bridge: MQTT 桥接实例
    :param event_bus: EventBus 实例（用于 action_result WS 订阅）
    :param auth_dependency: 已废弃，认证直接使用 get_current_user
    :return: 配置完成的路由
    '''
    global _engine, _mqtt_bridge, _event_bus
    _engine = engine
    _mqtt_bridge = mqtt_bridge
    _event_bus = event_bus
    return router


# ────────────────────────── HTTP 接口 ──────────────────────────


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, current_user: User = Depends(get_current_user)):
    '''
    :brief 文本对话接口（消息自动持久化到 DB）
    :param request: 对话请求
    :param current_user: 当前认证用户
    :return: 对话响应
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    try:
        response = await _engine.chat(request, _mqtt_bridge, user_id=current_user.id)
        return response
    except Exception as e:
        logger.error("[Router] 对话处理失败: %s", e)
        return JSONResponse(status_code=500, content={"detail": "对话处理失败"})


@router.get("/history/list")
async def list_conversations(
    current_user: User = Depends(get_current_user),
    limit: int = Query(20, ge=1, le=100, description="最大返回数"),
):
    '''
    :brief 获取当前用户的会话列表
    :return: 会话列表（按最后消息时间倒序）
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    conversations = _engine.ctx.get_user_conversations(current_user.id, limit=limit)
    return {"conversations": conversations, "total": len(conversations)}


@router.get("/history")
async def get_history(
    conversation_id: str = Query(..., description="会话 ID"),
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(50, ge=1, le=200, description="每页条数"),
):
    '''
    :brief 获取对话历史（DB 分页查询或内存回退）
    :param conversation_id: 会话 ID
    :param current_user: 当前认证用户
    :return: 对话历史记录
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    result = _engine.ctx.get_history_from_db(conversation_id, current_user.id, page, limit)
    if result:
        return result

    messages = _engine.ctx.get_history(conversation_id)
    return ConversationHistory(messages=messages, conversation_id=conversation_id)


@router.delete("/history/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 删除整个会话（仅限当前用户的会话）
    :param conversation_id: 会话 ID
    :param current_user: 当前认证用户
    :return: 操作结果
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    count = _engine.ctx.delete_conversation(conversation_id, current_user.id)
    return {
        "message": "对话历史已删除",
        "conversation_id": conversation_id,
        "deleted_count": count,
    }


@router.get("/history/{conversation_id}/actions")
async def get_action_results(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    limit: int = Query(50, ge=1, le=200, description="最大返回数"),
):
    '''
    :brief 获取会话动作受理/失败记录
    :desc 这些记录表示后端命令通道结果，不表示机器人动作最终成功。
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    return _engine.ctx.get_action_results(conversation_id, current_user.id, limit)


@router.delete("/history")
async def clear_history(
    conversation_id: str = Query(..., description="会话 ID"),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 清空对话历史（兼容旧接口）
    :param conversation_id: 会话 ID
    :param current_user: 当前认证用户
    :return: 操作结果
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    _engine.ctx.clear(conversation_id)
    return {"message": "对话历史已清空", "conversation_id": conversation_id}


@router.post("/voice", response_model=ChatResponse)
async def voice_chat(request: VoiceRequest, current_user: User = Depends(get_current_user)):
    '''
    :brief 语音对话接口（Base64 编码音频）
    :param request: 语音请求（含 Base64 音频数据）
    :param current_user: 当前认证用户
    :return: 对话响应
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    try:
        response = await _engine.voice_chat(
            audio_data=request.audio_data,
            audio_format=request.format,
            device_id=request.device_id,
            mqtt_bridge=_mqtt_bridge,
        )
        return response
    except Exception as e:
        logger.error("[Router] 语音对话处理失败: %s", e)
        return JSONResponse(status_code=500, content={"detail": "语音对话处理失败"})


@router.post("/voice/upload", response_model=ChatResponse)
async def voice_upload(
    current_user: User = Depends(get_current_user),
    file: UploadFile = File(..., description="音频文件（wav/mp3/webm）"),
    device_id: Optional[str] = Query(None, description="目标设备 ID"),
):
    '''
    :brief 语音对话接口（文件上传）
    :param current_user: 当前认证用户
    :param file: 音频文件
    :param device_id: 目标设备 ID
    :return: 对话响应
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    import base64
    try:
        audio_bytes = await file.read()
        audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
        fmt = file.filename.rsplit(".", 1)[-1] if file.filename else "wav"
        response = await _engine.voice_chat(
            audio_data=audio_b64,
            audio_format=fmt,
            device_id=device_id,
            mqtt_bridge=_mqtt_bridge,
        )
        return response
    except Exception as e:
        logger.error("[Router] 语音文件处理失败: %s", e)
        return JSONResponse(status_code=500, content={"detail": "语音文件处理失败"})


# ────────────────────────── WebSocket 接口 ──────────────────────────


@router.websocket("/ws/{device_id}")
async def websocket_conversation(websocket: WebSocket, device_id: str):
    '''
    :brief 实时对话 WebSocket 端点
    :param websocket: WebSocket 连接
    :param device_id: 设备 ID
    '''
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=WS_CLOSE_AUTH_REQUIRED, reason="需要认证")
        return

    # 验证 token
    from backend.auth.jwt_handler import verify_token
    payload = verify_token(token)
    if payload is None:
        await websocket.close(code=WS_CLOSE_AUTH_INVALID, reason="Token 无效或已过期")
        return

    await websocket.accept()
    user_id = payload.get("sub")
    logger.info("[WS] 用户 %s 设备 %s 已连接对话通道", user_id, device_id)

    conv_id: Optional[str] = None

    action_result_unsub = None

    def _on_action_result(event):
        try:
            import asyncio
            asyncio.get_event_loop().create_task(websocket.send_json({
                "type": "action_result",
                "command_id": getattr(event, "command_id", ""),
                "op": getattr(event, "op", ""),
                "status": getattr(event, "status", ""),
                "message": getattr(event, "message", ""),
                "timestamp": getattr(event, "timestamp", 0.0),
            }))
        except Exception:
            pass

    if _event_bus is not None:
        from core.pub.event.runtime import RuntimeActionResultEvent
        _event_bus.subscribe(RuntimeActionResultEvent, _on_action_result)
        action_result_unsub = RuntimeActionResultEvent

    try:
        while True:
            raw = await receive_text_with_heartbeat(websocket)
            data = parse_json_text(raw)
            if data is None:
                await websocket.send_json(make_error("invalid_json", "无效的 JSON 格式"))
                continue

            if await respond_to_heartbeat(websocket, data):
                continue

            msg_type = data.get("type", "message")
            if msg_type == "subscribe_actions":
                await websocket.send_json({"type": "subscribed", "channel": "action_results"})
                continue

            if msg_type != "message":
                await websocket.send_json(make_error("unknown_type", f"未知消息类型: {msg_type}"))
                continue

            message = data.get("content", data.get("message", "")).strip()
            if not message:
                await websocket.send_json(make_error("empty_message", "消息不能为空"))
                continue

            request = ChatRequest(
                message=message,
                device_id=device_id,
                conversation_id=conv_id,
            )

            if _engine is None:
                await websocket.send_json(make_error("engine_unavailable", "对话引擎未就绪", retryable=True))
                continue

            try:
                async for event in _engine.chat_stream(request, _mqtt_bridge, user_id=user_id):
                    await websocket.send_json(event)
                    # 更新会话 ID
                    if event.get("type") == "reply" and event.get("conversation_id"):
                        conv_id = event["conversation_id"]
            except Exception as e:
                logger.error("[WS] 流式对话处理失败: %s", e)
                await websocket.send_json(make_error("conversation_failed", "对话处理失败", retryable=True))

    except WebSocketDisconnect:
        logger.info("[WS] 用户 %s 设备 %s 已断开对话通道", user_id, device_id)
    except WebSocketIdleTimeout:
        logger.info("[WS] 用户 %s 设备 %s 对话通道空闲超时", user_id, device_id)
    finally:
        if action_result_unsub is not None and _event_bus is not None:
            try:
                _event_bus.unsubscribe(action_result_unsub, _on_action_result)
            except Exception:
                pass
