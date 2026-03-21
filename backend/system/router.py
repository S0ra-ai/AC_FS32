'''
:brief 系统路由
:desc 提供系统状态、性能监控、模块列表、HAL 设备状态、配置读写及关机接口。
     供前端 Dashboard 和 Settings 页面使用。

:author AC_FS32
:date 2026/03/19
:version 2.0.0
:history
    2.0.0 - 2026/03/21
        :brief 新增 performance/modules/hal/shutdown 端点；
               修复 DB 会话泄漏；版本号动态化
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import logging
import os
import signal
import sys
import time

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from typing import Any, Dict, List, Optional

from backend.auth.jwt_handler import get_current_user
from backend.config import settings
from backend.database.models import Device, TelemetryRecord, User
from backend.database.session import get_db
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()

_start_time = time.time()

# ── 版本号 ───────────────────────────────────────────────────

_APP_VERSION: Optional[str] = None


def _get_version() -> str:
    '''
    :brief 从 CHANGELOG 首行提取项目版本号
    :return 版本字符串，读取失败返回 "unknown"
    '''
    global _APP_VERSION
    if _APP_VERSION is not None:
        return _APP_VERSION

    try:
        changelog_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "CHANGELOG",
        )
        with open(changelog_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("## "):
                    ver = line.split("##")[1].strip().split(" ")[0].strip("[]")
                    if ver:
                        _APP_VERSION = ver
                        return _APP_VERSION
    except Exception as e:
        logger.warning("[System] 读取 CHANGELOG 版本失败: %s", e)

    _APP_VERSION = "unknown"
    return _APP_VERSION


# ── MQTT 连接状态辅助 ─────────────────────────────────────────

def _get_mqtt_connected() -> bool:
    '''
    :brief 安全获取 MQTT 连接状态
    '''
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        return mqtt_bridge.is_connected() if hasattr(mqtt_bridge, 'is_connected') else False
    except Exception as e:
        logger.debug("[System] MQTT 状态查询失败: %s", e)
        return False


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
    version: str = "unknown"
    mqtt: MqttStatus = Field(default_factory=MqttStatus)

class SystemConfig(BaseModel):
    mqtt: MqttStatus = Field(default_factory=MqttStatus)
    llm: LlmConfig = Field(default_factory=LlmConfig)
    users: List[Dict[str, Any]] = Field(default_factory=list)

class LlmConfigUpdate(BaseModel):
    llm: Optional[LlmConfig] = None

class PerformanceInfo(BaseModel):
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_used_mb: float = 0.0
    memory_total_mb: float = 0.0
    disk_percent: float = 0.0
    uptime_seconds: float = 0.0
    python_version: str = ""
    pid: int = 0

class ModuleInfo(BaseModel):
    name: str
    prefix: str
    endpoint_count: int
    status: str = "active"

class HalDeviceInfo(BaseModel):
    device_id: str
    name: str
    platform_type: int
    is_online: bool
    last_heartbeat: Optional[str] = None
    battery_mv: Optional[int] = None
    cpu_temp: Optional[float] = None

class ShutdownRequest(BaseModel):
    graceful: bool = True
    timeout: int = 5


# ── 端点 ────────────────────────────────────────────────────

@router.get("/status", response_model=SystemStatus)
async def get_system_status(user: User = Depends(get_current_user)):
    '''
    :brief 获取系统运行状态
    :return 系统状态信息（MQTT 连接、版本号等）
    '''
    return SystemStatus(
        status="ok",
        version=_get_version(),
        mqtt=MqttStatus(
            host=settings.MQTT_BROKER,
            port=settings.MQTT_PORT,
            connected=_get_mqtt_connected(),
        ),
    )


@router.get("/performance", response_model=ApiResponse)
async def get_system_performance(user: User = Depends(get_current_user)):
    '''
    :brief 获取服务器性能指标
    :return CPU/内存/磁盘使用率、进程运行时间
    '''
    import platform

    perf = PerformanceInfo(
        uptime_seconds=round(time.time() - _start_time, 1),
        python_version=platform.python_version(),
        pid=os.getpid(),
    )

    try:
        import psutil
        perf.cpu_percent = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory()
        perf.memory_percent = mem.percent
        perf.memory_used_mb = round(mem.used / 1024 / 1024, 1)
        perf.memory_total_mb = round(mem.total / 1024 / 1024, 1)
        disk = psutil.disk_usage("/")
        perf.disk_percent = disk.percent
    except ImportError:
        logger.debug("[System] psutil 未安装，性能数据有限")
    except Exception as e:
        logger.warning("[System] 获取性能指标失败: %s", e)

    return ApiResponse(success=True, data=perf.model_dump())


@router.get("/modules", response_model=ApiResponse)
async def get_system_modules(user: User = Depends(get_current_user)):
    '''
    :brief 获取已加载路由模块列表
    :return 各业务路由的名称、前缀、端点数量
    '''
    from fastapi.routing import APIRoute

    modules: List[Dict[str, Any]] = []
    seen_prefixes: set = set()

    try:
        from backend.main import app as main_app
        for route in main_app.routes:
            if hasattr(route, "path") and hasattr(route, "routes"):
                prefix = getattr(route, "path", "")
                if prefix in seen_prefixes or not prefix.startswith("/api"):
                    continue
                seen_prefixes.add(prefix)

                endpoint_count = sum(
                    1 for r in getattr(route, "routes", [])
                    if isinstance(r, APIRoute)
                )
                tag = prefix.replace("/api/", "").replace("/", "")
                modules.append(ModuleInfo(
                    name=tag or "root",
                    prefix=prefix,
                    endpoint_count=endpoint_count,
                ).model_dump())
    except Exception as e:
        logger.warning("[System] 获取模块列表失败: %s", e)

    return ApiResponse(success=True, data=modules)


@router.get("/hal", response_model=ApiResponse)
async def get_hal_devices(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    '''
    :brief 获取 HAL 设备状态
    :desc 从数据库读取已注册设备及其最新遥测数据。
    :return 设备列表（含在线状态、电池、温度）
    '''
    devices = db.query(Device).all()
    result: List[Dict[str, Any]] = []

    for dev in devices:
        latest = (
            db.query(TelemetryRecord)
            .filter(TelemetryRecord.device_id == dev.id)
            .order_by(TelemetryRecord.timestamp.desc())
            .first()
        )

        info = HalDeviceInfo(
            device_id=dev.device_id,
            name=dev.name,
            platform_type=dev.platform_type,
            is_online=dev.is_online,
            last_heartbeat=str(dev.last_heartbeat) if dev.last_heartbeat else None,
            battery_mv=latest.battery_mv if latest else None,
            cpu_temp=latest.cpu_temp if latest else None,
        )
        result.append(info.model_dump())

    return ApiResponse(success=True, data=result)


@router.get("/config", response_model=SystemConfig)
async def get_system_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    '''
    :brief 获取系统配置
    :return MQTT 配置、LLM 配置、用户列表
    '''
    users_data = []
    try:
        db_users = db.query(User).all()
        users_data = [
            {
                "username": u.username,
                "role": u.role,
                "created_at": str(u.created_at) if u.created_at else None,
            }
            for u in db_users
        ]
    except Exception as e:
        logger.warning("[System] 查询用户列表失败: %s", e)

    return SystemConfig(
        mqtt=MqttStatus(
            host=settings.MQTT_BROKER,
            port=settings.MQTT_PORT,
            connected=_get_mqtt_connected(),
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


@router.post("/shutdown", response_model=ApiResponse)
async def shutdown_system(
    req: ShutdownRequest,
    user: User = Depends(get_current_user),
):
    '''
    :brief 关闭系统服务
    :desc 仅管理员可调用。向当前进程发送终止信号。
    :param req: 关机参数（graceful、timeout）
    :return 操作结果（成功后进程即将退出）
    '''
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="仅管理员可执行关机操作",
        )

    logger.warning("[System] 管理员 %s 请求关闭系统 (graceful=%s)", user.username, req.graceful)

    if req.graceful:
        os.kill(os.getpid(), signal.SIGTERM)
    else:
        sys.exit(0)

    return ApiResponse(success=True, message="系统正在关闭")
