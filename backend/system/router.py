'''
:brief 系统路由
:desc 提供系统状态查询、配置读写接口。
     供前端 Dashboard 和 Settings 页面使用。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional

from backend.auth.jwt_handler import get_current_user
from backend.config import settings
from backend.database.models import User
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()


# ── 响应模型 ────────────────────────────────────────────────

class MqttStatus(BaseModel):
    host: str = ""
    port: int = 1883
    connected: bool = False

class LlmConfig(BaseModel):
    provider: str = ""
    model: str = ""
    api_url: str = ""

class SystemStatus(BaseModel):
    status: str = "ok"
    version: str = "1.2.1"
    mqtt: MqttStatus = Field(default_factory=MqttStatus)

class SystemConfig(BaseModel):
    mqtt: MqttStatus = Field(default_factory=MqttStatus)
    llm: LlmConfig = Field(default_factory=LlmConfig)
    users: List[Dict[str, Any]] = Field(default_factory=list)

class LlmConfigUpdate(BaseModel):
    llm: Optional[LlmConfig] = None


# ── 端点 ────────────────────────────────────────────────────

@router.get("/status", response_model=SystemStatus)
async def get_system_status(user: User = Depends(get_current_user)):
    '''
    :brief 获取系统运行状态
    :return 系统状态信息（MQTT 连接、版本号等）
    '''
    mqtt_connected = False
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        mqtt_connected = mqtt_bridge.is_connected() if hasattr(mqtt_bridge, 'is_connected') else False
    except Exception:
        pass

    return SystemStatus(
        status="ok",
        version="1.2.1",
        mqtt=MqttStatus(
            host=settings.MQTT_BROKER,
            port=settings.MQTT_PORT,
            connected=mqtt_connected,
        ),
    )


@router.get("/config", response_model=SystemConfig)
async def get_system_config(user: User = Depends(get_current_user)):
    '''
    :brief 获取系统配置
    :return MQTT 配置、LLM 配置、用户列表
    '''
    mqtt_connected = False
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        mqtt_connected = mqtt_bridge.is_connected() if hasattr(mqtt_bridge, 'is_connected') else False
    except Exception:
        pass

    # 查询用户列表
    users_data = []
    try:
        from backend.database.session import SessionLocal
        db = SessionLocal()
        try:
            db_users = db.query(User).all()
            users_data = [
                {
                    "username": u.username,
                    "role": getattr(u, 'role', 'user'),
                    "created_at": str(u.created_at) if hasattr(u, 'created_at') else None,
                }
                for u in db_users
            ]
        finally:
            db.close()
    except Exception as e:
        logger.warning("[System] 查询用户列表失败: %s", e)

    return SystemConfig(
        mqtt=MqttStatus(
            host=settings.MQTT_BROKER,
            port=settings.MQTT_PORT,
            connected=mqtt_connected,
        ),
        llm=LlmConfig(
            provider="ollama",
            model=settings.LLM_MODEL,
            api_url=settings.LLM_BASE_URL,
        ),
        users=users_data,
    )


@router.put("/config", response_model=ApiResponse)
async def update_system_config(
    update: LlmConfigUpdate,
    user: User = Depends(get_current_user),
):
    '''
    :brief 更新系统配置
    :desc 当前仅支持更新 LLM 配置（provider、model、api_url）。
         配置更新为运行时生效，不持久化到 .env 文件。
    :param update: 待更新的配置字段
    :return 操作结果
    '''
    if update.llm:
        if update.llm.model:
            settings.LLM_MODEL = update.llm.model
        if update.llm.api_url:
            settings.LLM_BASE_URL = update.llm.api_url
        logger.info("[System] LLM 配置已更新: model=%s, url=%s",
                     settings.LLM_MODEL, settings.LLM_BASE_URL)

    return ApiResponse(success=True, message="配置已更新")
