'''
:brief FastAPI 应用入口
:desc 配置中间件、生命周期事件、路由挂载及 WebSocket 端点。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.database.init_db import init_database

logger = logging.getLogger(__name__)


# ── 生命周期 ────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    '''
    :brief 应用生命周期管理
    :desc 启动时初始化数据库并启动 MQTT 桥接；关闭时清理资源。
    '''
    # 启动阶段
    logger.info("[Startup] 正在初始化数据库...")
    init_database()

    logger.info("[Startup] 正在启动 MQTT 桥接...")
    mqtt_bridge_instance = None
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        mqtt_bridge.start()
        mqtt_bridge_instance = mqtt_bridge
        logger.info("[Startup] MQTT 桥接已启动")
    except Exception as e:
        logger.warning("[Startup] MQTT 桥接启动失败，将以离线模式运行: %s", e)

    # 初始化对话引擎
    try:
        from backend.conversation.engine import ConversationEngine
        from backend.conversation.llm_client import LlmClient
        from backend.conversation.workflow_planner import WorkflowPlanner
        from backend.conversation.command_builder import ConversationCommandBuilder
        from backend.conversation.context_manager import ContextManager
        from backend.conversation.router import init_router as init_conv_router
        from backend.auth.jwt_handler import get_current_user
        from backend.database.session import SessionLocal

        llm_client = LlmClient(
            base_url=settings.LLM_BASE_URL,
            model=settings.LLM_MODEL,
            api_key=settings.LLM_API_KEY,
        )
        engine = ConversationEngine(
            llm_client=llm_client,
            workflow_planner=WorkflowPlanner(),
            command_builder=ConversationCommandBuilder(),
            context_manager=ContextManager(session_factory=SessionLocal),
        )
        init_conv_router(engine, mqtt_bridge_instance, get_current_user)
        logger.info("[Startup] 对话引擎已初始化")
    except Exception as e:
        logger.warning("[Startup] 对话引擎初始化失败: %s", e)

    logger.info("[Startup] AC_FS32 Control Server 就绪")
    yield

    # 关闭阶段
    logger.info("[Shutdown] 正在停止 MQTT 桥接...")
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        mqtt_bridge.stop()
    except Exception:
        pass
    logger.info("[Shutdown] 服务已关闭")


# ── 应用实例 ────────────────────────────────────────────────

app = FastAPI(
    title="AC_FS32 Control Server",
    version="1.2.1",
    description="智能机器人远程控制与监控平台",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── REST 路由 ───────────────────────────────────────────────

def _mount_routers() -> None:
    '''
    :brief 延迟挂载各业务路由
    :desc 使用延迟导入避免循环依赖，路由模块不存在时跳过并记录警告。
    '''
    router_modules = [
        ("backend.auth.router", "/api/auth", "认证"),
        ("backend.devices.router", "/api/devices", "设备"),
        ("backend.control.router", "/api/control", "控制"),
        ("backend.mapping.router", "/api/maps", "地图"),
        ("backend.analytics.router", "/api/analytics", "分析"),
        ("backend.fitness.router", "/api/fitness", "健身"),
        ("backend.conversation.router", "/api/conversation", "对话"),
        ("backend.system.router", "/api/system", "系统"),
        ("backend.admin.router", "/api/admin", "管理后台"),
        ("backend.achievements.router", "/api/achievements", "成就系统"),
        ("backend.teacher.router", "/api/teacher", "教师端"),
    ]
    for module_path, prefix, tag in router_modules:
        try:
            import importlib
            mod = importlib.import_module(module_path)
            app.include_router(mod.router, prefix=prefix, tags=[tag])
            logger.info("[Router] 已挂载 %s -> %s", tag, prefix)
        except (ImportError, AttributeError) as e:
            logger.warning("[Router] 跳过 %s: %s", module_path, e)


_mount_routers()


# ── WebSocket 端点 ──────────────────────────────────────────

def _mount_websockets() -> None:
    '''
    :brief 挂载 WebSocket 端点
    '''
    try:
        from backend.streaming.lidar_receiver import lidar_receiver
        from backend.streaming.ws_server import connection_manager

        @app.websocket("/ws/stream/{device_id}")
        async def ws_robot_stream(websocket: WebSocket, device_id: str):
            '''机器人端 LiDAR 流数据上报'''
            await lidar_receiver.handle_robot_ws(websocket, device_id)

        @app.websocket("/ws/monitor/{device_id}")
        async def ws_frontend_monitor(websocket: WebSocket, device_id: str):
            '''前端监控数据推送'''
            await connection_manager.connect(websocket, device_id)
            try:
                while True:
                    await websocket.receive_text()
            except Exception:
                await connection_manager.disconnect(websocket, device_id)

        logger.info("[WebSocket] 已挂载 /ws/stream, /ws/monitor")
    except ImportError as e:
        logger.warning("[WebSocket] 流模块加载失败: %s", e)

    # 对话 WS 已包含在 conversation router 中，无需额外挂载


_mount_websockets()


# ── 健康检查 ────────────────────────────────────────────────

@app.get("/api/health", tags=["系统"])
async def health_check():
    '''
    :brief 健康检查端点
    :return 服务状态信息
    '''
    return {
        "status": "ok",
        "service": "AC_FS32 Control Server",
        "version": "1.2.1",
    }
