'''
:brief 对话模块路由
:desc 提供文本对话、历史管理和 WebSocket 实时对话接口

:author AC_FS32
:date 2026/03/19
:version 2.0.0
:history
    2.0.0 - 2026/03/21
        :brief 对话历史 DB 持久化 + 分页查询 + 会话列表
    1.1.0 - 2026/03/19
        :brief 新增语音对话端点（Base64 + 文件上传）
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import json
import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from .schemas import ChatRequest, ChatResponse, ConversationHistory, VoiceRequest

logger = logging.getLogger(__name__)

router = APIRouter()

# 模块级引用，由 init_router() 注入
_engine = None
_mqtt_bridge = None
_get_current_user = None


def init_router(
    engine: Any,
    mqtt_bridge: Any,
    auth_dependency: Any = None,
) -> APIRouter:
    '''
    :brief 初始化路由并注入依赖
    :param engine: ConversationEngine 实例
    :param mqtt_bridge: MQTT 桥接实例
    :param auth_dependency: 认证依赖函数（可选）
    :return: 配置完成的路由
    '''
    global _engine, _mqtt_bridge, _get_current_user
    _engine = engine
    _mqtt_bridge = mqtt_bridge
    _get_current_user = auth_dependency
    return router


def _auth_required():
    '''返回认证依赖或空依赖'''
    if _get_current_user is not None:
        return Depends(_get_current_user)
    return None


# ────────────────────────── HTTP 接口 ──────────────────────────


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    '''
    :brief 文本对话接口（消息自动持久化到 DB）
    :param request: 对话请求
    :return: 对话响应
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    user_id = getattr(request, "user_id", None)

    try:
        response = await _engine.chat(request, _mqtt_bridge, user_id=user_id)
        return response
    except Exception as e:
        logger.error("[Router] 对话处理失败: %s", e)
        return JSONResponse(status_code=500, content={"detail": "对话处理失败"})


@router.get("/history/list")
async def list_conversations(
    user_id: str = Query(..., description="用户 ID"),
    limit: int = Query(20, ge=1, le=100, description="最大返回数"),
):
    '''
    :brief 获取用户的会话列表
    :param user_id: 用户 ID
    :return: 会话列表（按最后消息时间倒序）
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    conversations = _engine.ctx.get_user_conversations(user_id, limit=limit)
    return {"conversations": conversations, "total": len(conversations)}


@router.get("/history")
async def get_history(
    conversation_id: str = Query(..., description="会话 ID"),
    user_id: Optional[str] = Query(None, description="用户 ID（有则从 DB 分页查询）"),
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(50, ge=1, le=200, description="每页条数"),
):
    '''
    :brief 获取对话历史（DB 分页查询或内存回退）
    :param conversation_id: 会话 ID
    :return: 对话历史记录
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    if user_id:
        result = _engine.ctx.get_history_from_db(conversation_id, user_id, page, limit)
        return result

    messages = _engine.ctx.get_history(conversation_id)
    return ConversationHistory(messages=messages, conversation_id=conversation_id)


@router.delete("/history/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user_id: Optional[str] = Query(None, description="用户 ID"),
):
    '''
    :brief 删除整个会话
    :param conversation_id: 会话 ID
    :return: 操作结果
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    if user_id:
        count = _engine.ctx.delete_conversation(conversation_id, user_id)
        return {
            "message": "对话历史已删除",
            "conversation_id": conversation_id,
            "deleted_count": count,
        }

    _engine.ctx.clear(conversation_id)
    return {"message": "对话历史已清空", "conversation_id": conversation_id}


@router.delete("/history")
async def clear_history(conversation_id: str = Query(..., description="会话 ID")):
    '''
    :brief 清空对话历史（兼容旧接口）
    :param conversation_id: 会话 ID
    :return: 操作结果
    '''
    if _engine is None:
        return JSONResponse(status_code=503, content={"detail": "对话引擎未就绪"})

    _engine.ctx.clear(conversation_id)
    return {"message": "对话历史已清空", "conversation_id": conversation_id}


@router.post("/voice", response_model=ChatResponse)
async def voice_chat(request: VoiceRequest):
    '''
    :brief 语音对话接口（Base64 编码音频）
    :param request: 语音请求（含 Base64 音频数据）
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
    file: UploadFile = File(..., description="音频文件（wav/mp3/webm）"),
    device_id: Optional[str] = Query(None, description="目标设备 ID"),
):
    '''
    :brief 语音对话接口（文件上传）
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
    # 可选 token 认证
    token = websocket.query_params.get("token")
    if _get_current_user is not None and not token:
        await websocket.close(code=4001, reason="需要认证")
        return

    await websocket.accept()
    logger.info("[WS] 设备 %s 已连接对话通道", device_id)

    conv_id: Optional[str] = None

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"error": "无效的 JSON 格式"})
                continue

            message = data.get("message", "").strip()
            if not message:
                await websocket.send_json({"error": "消息不能为空"})
                continue

            request = ChatRequest(
                message=message,
                device_id=device_id,
                conversation_id=conv_id,
            )

            if _engine is None:
                await websocket.send_json({"error": "对话引擎未就绪"})
                continue

            try:
                response = await _engine.chat(request, _mqtt_bridge)
                conv_id = response.conversation_id
                await websocket.send_json({
                    "reply": response.reply,
                    "conversation_id": response.conversation_id,
                    "actions": [a.model_dump() for a in response.actions],
                })
            except Exception as e:
                logger.error("[WS] 对话处理失败: %s", e)
                await websocket.send_json({"error": "对话处理失败"})

    except WebSocketDisconnect:
        logger.info("[WS] 设备 %s 已断开对话通道", device_id)
