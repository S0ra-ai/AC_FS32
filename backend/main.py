'''
:brief FastAPI 应用入口
:desc 配置中间件、生命周期事件、路由挂载及 WebSocket 端点。

:author AC_FS32
:date 2026/03/19
:version 2.0.1
:history
    2.1.0 - 2026/04/27
        :brief BE-01 归档 fitness/teacher 模块至 bak/，原路由替换为 410 Gone 占位（30 天 sunset）
    2.0.1 - 2026/03/22
        :brief 添加 logging.basicConfig 使 backend 模块日志可见
    2.0.0 - 2026/03/21
        :brief 新增 /ws 和 /ws/fitness 广播端点; WebSocketDisconnect 处理
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query as WsQuery
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.database.init_db import init_database
from backend.ws.protocol import (
    WebSocketIdleTimeout,
    parse_json_text,
    receive_text_with_heartbeat,
    respond_to_heartbeat,
)

# 配置根日志级别，使 backend.* 模块日志可见
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s - %(message)s")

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
            workflow_planner=WorkflowPlanner(llm_client),
            command_builder=ConversationCommandBuilder(),
            context_manager=ContextManager(session_factory=SessionLocal),
        )
        init_conv_router(engine, mqtt_bridge_instance, get_current_user)
        logger.info("[Startup] 对话引擎已初始化")
    except Exception as e:
        logger.warning("[Startup] 对话引擎初始化失败: %s", e)

    logger.info("[Startup] 正在恢复 BE-06 compute worker 任务状态...")
    try:
        from backend.compute_worker import start_app_worker_if_enabled
        worker = start_app_worker_if_enabled()
        if worker is None:
            logger.info("[Startup] BE-06 compute worker 内嵌线程未启用，使用 scripts/run_compute_worker.py 独立进程")
        else:
            logger.info("[Startup] BE-06 compute worker 内嵌线程已启动")
    except Exception as e:
        logger.warning("[Startup] BE-06 compute worker 初始化失败: %s", e)

    logger.info("[Startup] AC_FS32 Control Server 就绪")
    yield

    # 关闭阶段
    logger.info("[Shutdown] 正在停止 BE-06 compute worker...")
    try:
        from backend.compute_worker import stop_app_worker
        stop_app_worker()
    except Exception:
        pass

    logger.info("[Shutdown] 正在停止 MQTT 桥接...")
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        mqtt_bridge.stop()
    except Exception:
        pass
    logger.info("[Shutdown] 服务已关闭")


# ── 应用实例 ────────────────────────────────────────────────

app = FastAPI(
    title="智巡 ZhiXun API",
    version="0.7.1",
    description=(
        "智巡 ZhiXun 机器人小车控制与监控后端。\n\n"
        "提供设备、控制、地图、流式数据、对话、分析、系统、管理后台、成就等领域 REST 接口，"
        "以及监控/流数据 WebSocket。fitness/teacher 路由自 v1.35 起已废弃（BE-01），"
        "保留 30 天 410 Gone 占位至 2026-05-27。"
    ),
    lifespan=lifespan,
    openapi_tags=[
        {"name": "meta", "description": "顶层健康检查与就绪探针（/health, /ready）"},
        {"name": "认证", "description": "登录、注册、Token 刷新"},
        {"name": "设备", "description": "机器人设备注册、列表、状态查询"},
        {"name": "控制", "description": "设备远程控制指令下发"},
        {"name": "地图", "description": "建图、地图查询与图片"},
        {"name": "流式数据", "description": "摄像头 / LiDAR 等实时流"},
        {"name": "分析", "description": "遥测数据聚合与报表"},
        {"name": "对话", "description": "LLM 对话与语音入口"},
        {"name": "系统", "description": "系统状态、性能、HAL、配置"},
        {"name": "管理后台", "description": "用户、班级、设备等管理操作"},
        {"name": "成就系统", "description": "成就规则与解锁"},
    ],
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
        ("backend.streaming.router", "/api/streams", "流式数据"),
        ("backend.analytics.router", "/api/analytics", "分析"),
        ("backend.conversation.router", "/api/conversation", "对话"),
        ("backend.system.router", "/api/system", "系统"),
        ("backend.admin.router", "/api/admin", "管理后台"),
        ("backend.achievements.router", "/api/achievements", "成就系统"),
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


# ── 顶层 meta 路由（/health, /ready）— RES-04 systemd 探针契约 ──
from backend.health import router as _health_router
app.include_router(_health_router)


# ── 已弃用路由占位（BE-01：fitness / teacher，30 天 sunset） ──
from backend._deprecated.sunset import fitness_router as _deprecated_fitness_router
from backend._deprecated.sunset import teacher_router as _deprecated_teacher_router

app.include_router(_deprecated_fitness_router, prefix="/api/fitness", include_in_schema=False)
app.include_router(_deprecated_teacher_router, prefix="/api/teacher", include_in_schema=False)
logger.info("[Router] 已挂载 deprecated 占位 /api/fitness, /api/teacher (410 Gone, sunset=2026-05-27)")


# ── WebSocket 端点 ──────────────────────────────────────────

# 通用广播管理器
class _BroadcastManager:
    '''
    :brief 轻量广播管理器
    :desc 管理 WebSocket 连接并支持按频道广播消息。
    '''

    def __init__(self):
        self._channels: dict[str, set[WebSocket]] = {}

    async def connect(self, ws: WebSocket, channel: str = "default"):
        await ws.accept()
        self._channels.setdefault(channel, set()).add(ws)

    def disconnect(self, ws: WebSocket, channel: str = "default"):
        ch = self._channels.get(channel)
        if ch:
            ch.discard(ws)

    async def broadcast(self, data: dict, channel: str = "default"):
        import json
        msg = json.dumps(data)
        for ws in list(self._channels.get(channel, [])):
            try:
                await ws.send_text(msg)
            except Exception:
                self.disconnect(ws, channel)


_broadcast = _BroadcastManager()


def _mount_websockets() -> None:
    '''
    :brief 挂载 WebSocket 端点
    '''
    # /ws — 通用系统监控广播
    @app.websocket("/ws")
    async def ws_system_monitor(websocket: WebSocket, token: str = WsQuery(None)):
        '''前端通用系统监控 WebSocket'''
        await _broadcast.connect(websocket, "monitor")
        logger.info("[WebSocket] 监控客户端已连接 /ws")
        try:
            while True:
                raw = await receive_text_with_heartbeat(websocket)
                msg = parse_json_text(raw)
                if await respond_to_heartbeat(websocket, msg):
                    continue
        except (WebSocketDisconnect, WebSocketIdleTimeout):
            _broadcast.disconnect(websocket, "monitor")
            logger.info("[WebSocket] 监控客户端已断开 /ws")
        except Exception as e:
            _broadcast.disconnect(websocket, "monitor")
            logger.warning("[WebSocket] 监控客户端异常断开 /ws: %s", e)

    # /ws/fitness — 已废弃（BE-01）：建立后立即关闭并附 sunset 信息
    @app.websocket("/ws/fitness")
    async def ws_fitness_deprecated(websocket: WebSocket, token: str = WsQuery(None)):
        '''健身实时数据推送（已废弃，v1.35 起返回 1008 关闭）'''
        await websocket.accept()
        try:
            await websocket.send_json({
                "type": "deprecated",
                "code": 410,
                "message": "/ws/fitness 已废弃（BE-01），将于 2026-05-27 完全下线",
                "sunset": "2026-05-27",
            })
        finally:
            await websocket.close(code=1008, reason="endpoint deprecated")
        logger.info("[WebSocket] /ws/fitness 已废弃连接被立即关闭")

    # 设备级 WebSocket（需要 streaming 模块）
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
                    raw = await receive_text_with_heartbeat(websocket)
                    msg = parse_json_text(raw)
                    if await respond_to_heartbeat(websocket, msg):
                        continue
            except (WebSocketDisconnect, WebSocketIdleTimeout):
                await connection_manager.disconnect(websocket, device_id)
            except Exception as e:
                logger.warning("[WebSocket] 设备监控异常断开 device=%s: %s", device_id, e)
                await connection_manager.disconnect(websocket, device_id)

        logger.info("[WebSocket] 已挂载 /ws, /ws/stream, /ws/monitor (/ws/fitness deprecated)")
    except ImportError as e:
        logger.info("[WebSocket] 已挂载 /ws (/ws/fitness deprecated)")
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
