'''
:brief FastAPI 监控服务
:desc 
    提供 REST API + WebSocket 双向通信的监控服务。
    - REST 端点查询系统状态、事件类型、HAL 设备、子模块
    - WebSocket 双向通信（Push + 客户端命令 + 实时事件流）
    - 静态文件服务（web/ 前端）
    - 事件发布接口（支持事件类型自省）
    - 子模块控制（start/stop/reload）
    - 安全：CORS、API Key 认证、输入校验、速率限制
    - 可靠性：WebSocket 心跳、消息大小限制

:author AI
:date 2026/02/05
:version 7.0.1
:history
    7.0.1 - 2026/03/23
        :brief 修复仿真API stateStore属性名错误(应为state_store)
    7.0.0 - 2026/03/27
        :brief 仿真平台 API: 进入/退出仿真模式, 里程计/LiDAR/命令注入, 导航目标, SLAM地图获取,
               仿真状态聚合, teleop drive_mode 支持
    6.5.0 - 2026/03/23
        :brief 新增音频设备选择 API (GET/POST /api/audio/devices, /api/audio/device), 支持热切换
    6.4.0 - 2026/03/23
        :brief 新增事件中文别名 API (GET /api/event_aliases), 覆盖 153 个事件类
    6.2.0 - 2026/03/23
        :brief 新增音量控制 API (GET/POST /api/audio/volume) + WebSocket 广播
    6.1.0 - 2026/03/21
        :brief 新增 POST /api/system/shutdown 端点（发布 SystemShutdownRequestEvent）
    6.0.0 - 2026/05/19
        :brief Monitor v7.0: 事件统计API、事件/状态导出API
    5.0.0 - 2026/03/22
        :brief Monitor v6.0: 新增配置/模型/模块维度订阅者API, 修复event_flow bug, 增强模块信息
    4.0.0 - 2026/03/21
        :brief 工作流引擎集成, 事件流图API, 增强事件类型自省, 动态表单支持
    3.0.0 - 2026/03/21
        :brief 安全加固 (CORS/Auth/Validation/RateLimit), WS 心跳, 性能缓存
    2.0.0 - 2026/03/20
        :brief 重大扩展：事件类型自省、HAL 状态、模块控制、实时事件推送、前端重设计
    1.0.0 - 2026/02/05
        :brief 初始版本，替代 MonitorServer
'''
from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Set, Optional, Any, Dict, List

try:
    import psutil
    _PSUTIL_AVAILABLE = True
except ImportError:
    psutil = None
    _PSUTIL_AVAILABLE = False

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore
    from core.DataBuffer import DataBuffer
    from core.StreamChannel import StreamChannel

try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException, Depends
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse, JSONResponse
    import uvicorn
    _FASTAPI_AVAILABLE = True
except ImportError:
    _FASTAPI_AVAILABLE = False
    # 为类型检查器提供占位
    if TYPE_CHECKING:
        from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException, Depends
        from fastapi.middleware.cors import CORSMiddleware
        from fastapi.staticfiles import StaticFiles
        from fastapi.responses import FileResponse, JSONResponse
        import uvicorn

logger = logging.getLogger("MonitorAPI")


# ============ 安全组件 ============

class _TokenBucket:
    '''
    :brief 令牌桶速率限制器
    :desc 每个客户端 IP 独立的令牌桶，支持突发请求
    '''
    def __init__(self, rate: float = 10.0, burst: int = 20):
        self._rate = rate
        self._burst = burst
        self._buckets: Dict[str, list] = {}
        self._lock = threading.Lock()
    
    def allow(self, key: str) -> bool:
        '''检查请求是否被允许'''
        now = time.time()
        with self._lock:
            if key not in self._buckets:
                self._buckets[key] = [self._burst - 1, now]
                return True
            tokens, last = self._buckets[key]
            elapsed = now - last
            tokens = min(self._burst, tokens + elapsed * self._rate)
            if tokens < 1:
                return False
            self._buckets[key] = [tokens - 1, now]
            return True


class MonitorAPI:
    '''
    :brief FastAPI 监控服务
    :desc 提供 REST + WebSocket 双向监控，附带静态前端
    '''
    
    def __init__(
        self,
        event_bus: "EventBus",
        state_store: "StateStore",
        data_buffer: "DataBuffer",
        channels: dict,
        host: str = "127.0.0.1",
        port: int = 9090,
        update_interval: float = 0.5,
        main_controller: Optional[Any] = None,
        api_key: Optional[str] = None,
        cors_origins: Optional[List[str]] = None,
        rate_limit: float = 10.0,
        ws_ping_interval: float = 30.0,
        ws_max_message_size: int = 65536,
    ):
        if not _FASTAPI_AVAILABLE:
            logger.warning("fastapi/uvicorn not installed. Monitor API disabled. Run: pip install fastapi uvicorn")
            self._available = False
            return
        
        self._available = True
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.channels = channels
        self._main_controller = main_controller
        
        self.host = host
        self.port = port
        self.update_interval = update_interval
        
        # 安全配置
        self._api_key = api_key
        self._cors_origins = cors_origins or ["*"]
        self._rate_limiter = _TokenBucket(rate=rate_limit, burst=int(rate_limit * 2))
        self._ws_ping_interval = ws_ping_interval
        self._ws_max_message_size = ws_max_message_size
        
        # WebSocket 连接（多线程访问，需加锁）
        self._ws_clients: Set[WebSocket] = set()
        self._ws_clients_lock = threading.Lock()
        
        # Fitness WebSocket 连接
        self._fitness_ws_clients: Set[WebSocket] = set()
        self._fitness_ws_clients_lock = threading.Lock()
        
        # 仿真 WebSocket 订阅者（复用 _ws_clients_lock）
        self._sim_ws_clients: Set[WebSocket] = set()
        
        # 事件历史（EventBus 线程写入，API 线程读取，需加锁）
        self._event_history: list = []
        self._event_history_lock = threading.Lock()
        self._max_history = 200
        
        # 事件统计计数器
        self._event_type_counts: dict = {}
        self._event_total_count: int = 0
        self._event_error_count: int = 0
        self._event_stats_lock = threading.Lock()
        
        # 控制标志
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._server: Optional[Any] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._start_time = time.time()
        
        # 事件类型缓存 (30s TTL)
        self._event_types_cache: Optional[list] = None
        self._event_types_cache_time: float = 0
        self._event_types_cache_ttl: float = 30.0
        
        # 订阅所有事件
        from core.EventBus import Event
        self.event_bus.subscribe(Event, self._on_any_event)
        
        # 创建 FastAPI 应用
        self.app = self._create_app()
    
    def _create_app(self) -> "FastAPI":
        '''创建 FastAPI 应用'''
        app = FastAPI(title="AC_FS32 Monitor", docs_url=None, redoc_url=None)
        
        # CORS 中间件
        app.add_middleware(
            CORSMiddleware,
            allow_origins=self._cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # 认证依赖（仅 POST 端点需要）
        api_key = self._api_key
        async def require_auth(request: Request):
            if not api_key:
                return
            auth = request.headers.get("Authorization", "")
            if auth == f"Bearer {api_key}":
                return
            raise HTTPException(status_code=401, detail="Invalid or missing API key")
        
        # 速率限制依赖（仅 POST 端点）
        rate_limiter = self._rate_limiter
        async def check_rate_limit(request: Request):
            client_ip = request.client.host if request.client else "unknown"
            if not rate_limiter.allow(client_ip):
                raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        # --- REST 端点 (GET - 只读, 无需认证) ---
        
        @app.get("/api/status")
        async def get_status():
            '''系统总览'''
            return self._collect_system_data()
        
        @app.get("/api/states")
        async def get_states():
            '''所有状态'''
            return self._get_states()
        
        @app.get("/api/events")
        async def get_events():
            '''事件历史'''
            with self._event_history_lock:
                history = self._event_history[-50:]
            return {"events": history}
        
        @app.get("/api/subscribers")
        async def get_subscribers():
            '''事件订阅关系'''
            return self._get_event_subscribers()
        
        @app.get("/api/databuffer")
        async def get_databuffer():
            '''DataBuffer 状态'''
            return self._get_databuffer_status()
        
        @app.get("/api/streams")
        async def get_streams():
            '''StreamChannel 统计'''
            return self._get_stream_stats()
        
        @app.get("/api/performance")
        async def get_performance():
            '''系统性能指标'''
            return self._get_performance()
        
        @app.get("/api/modules")
        async def get_modules():
            '''子模块列表'''
            return self._get_modules()
        
        @app.get("/api/event_types")
        async def get_event_types():
            '''所有可用事件类型及字段定义 (增强版: 含描述/分类/枚举)'''
            return {"event_types": self._get_event_types()}
        
        @app.get("/api/event_flow")
        async def get_event_flow():
            '''模块事件订阅拓扑图数据'''
            return self._get_event_flow()
        
        @app.get("/api/workflows")
        async def get_workflows():
            '''列出所有已注册的工作流'''
            return {"workflows": self._get_workflows()}
        
        @app.get("/api/workflows/running")
        async def get_workflow_running():
            '''获取当前运行中的工作流状态'''
            return self._get_workflow_running()
        
        @app.get("/api/workflows/{workflow_id}")
        async def get_workflow_detail(workflow_id: str):
            '''获取工作流详情'''
            detail = self._get_workflow_detail(workflow_id)
            if detail is None:
                return JSONResponse({"error": f"Workflow '{workflow_id}' not found"}, status_code=404)
            return detail
        
        @app.get("/api/hal")
        async def get_hal():
            '''HAL 设备状态'''
            return self._get_hal_status()
        
        @app.get("/api/configs")
        async def get_configs():
            '''配置管理器 - 列出所有配置文件及内容摘要'''
            return self._get_configs()
        
        @app.get("/api/models")
        async def get_models():
            '''模型管理器 - 列出所有注册模型信息'''
            return self._get_models()
        
        @app.get("/api/subscribers_by_module")
        async def get_subscribers_by_module():
            '''按模块维度组织的事件订阅关系'''
            return self._get_subscribers_by_module()
        
        @app.get("/api/event_statistics")
        async def get_event_statistics():
            '''事件统计: 总数/按类型/错误数/Top事件'''
            return self._get_event_statistics()

        @app.get("/api/event_runtime/diagnostics")
        async def get_event_runtime_diagnostics():
            '''事件运行时诊断: 慢 handler、仲裁状态、dispatcher、trace 摘要'''
            return self._get_event_runtime_diagnostics()

        @app.get("/api/capabilities")
        async def get_capabilities():
            '''能力矩阵: available/degraded/unavailable/unsupported + source_mode'''
            return self._get_capabilities()

        @app.get("/api/action_registry")
        async def get_action_registry():
            '''产品级原子动作目录及当前能力状态'''
            return self._get_action_registry()

        @app.get("/api/telemetry/summary")
        async def get_telemetry_summary():
            '''归一化机器人遥测摘要，供 Monitor/backend/user frontend 共用'''
            return self._get_telemetry_summary()

        @app.get("/api/task_trace")
        async def get_task_trace(limit: int = 80):
            '''统一任务/计划/动作轨迹，供 Monitor 和用户端解释执行进度'''
            return self._get_task_trace(limit=limit)
        
        @app.get("/api/export/events")
        async def export_events():
            '''导出事件历史为JSON下载'''
            return self._export_events()
        
        @app.get("/api/export/state")
        async def export_state():
            '''导出全部状态键值对为JSON下载'''
            return self._export_state()
        
        @app.post("/api/event", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def publish_event(request: Request):
            '''
            发布事件。body 格式: {"event_type": "ChassisMoveEvent", "params": {"linear_speed": 0.3}}
            '''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON body"}, status_code=400)
            
            # 输入校验
            event_type = body.get("event_type", "")
            params = body.get("params", {})
            
            if not isinstance(event_type, str) or len(event_type) > 100:
                return JSONResponse({"error": "event_type must be a string (max 100 chars)"}, status_code=400)
            if not isinstance(params, dict):
                return JSONResponse({"error": "params must be a dict"}, status_code=400)
            
            # params 大小限制 (10KB)
            params_size = len(json.dumps(params))
            if params_size > 10240:
                return JSONResponse({"error": f"params too large ({params_size} bytes, max 10240)"}, status_code=400)
            
            result = self._handle_publish_event(body)
            status_code = 200 if "error" not in result else 400
            if "error" not in result:
                logger.info(f"[API] Event published: {event_type} from {request.client.host if request.client else 'unknown'}")
            return JSONResponse(result, status_code=status_code)
        
        @app.post("/api/module/{action}/{module_name}", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def module_action(action: str, module_name: str, request: Request):
            '''子模块控制: start/stop/reload'''
            result = self._handle_module_action(action, module_name)
            if "error" not in result:
                logger.info(f"[API] Module {action}: {module_name} from {request.client.host if request.client else 'unknown'}")
            return JSONResponse(result, status_code=200 if "error" not in result else 400)
        
        @app.post("/api/workflows/{workflow_id}/execute", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def execute_workflow(workflow_id: str, request: Request):
            '''执行指定工作流'''
            result = self._handle_workflow_execute(workflow_id)
            if "error" not in result:
                logger.info(f"[API] Workflow execute: {workflow_id} from {request.client.host if request.client else 'unknown'}")
            return JSONResponse(result, status_code=200 if "error" not in result else 400)
        
        @app.post("/api/workflows/abort", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def abort_workflow(request: Request):
            '''中止当前运行的工作流'''
            result = self._handle_workflow_abort()
            if "error" not in result:
                logger.info(f"[API] Workflow abort from {request.client.host if request.client else 'unknown'}")
            return JSONResponse(result, status_code=200 if "error" not in result else 400)
        
        @app.post("/api/system/shutdown", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def system_shutdown(request: Request):
            '''请求系统优雅关闭'''
            try:
                body = await request.json() if request.headers.get("content-type") == "application/json" else {}
            except Exception:
                body = {}
            graceful = body.get("graceful", True)
            timeout = min(body.get("timeout", 5.0), 30.0)
            
            from core.pub.event.lifecycle import SystemShutdownRequestEvent
            self._event_bus.publish(SystemShutdownRequestEvent(
                source="MonitorAPI",
                graceful=graceful,
                timeout=timeout,
                reason=f"API shutdown request from {request.client.host if request.client else 'unknown'}",
            ))
            logger.info(f"[API] System shutdown requested from {request.client.host if request.client else 'unknown'}")
            return JSONResponse({"status": "shutdown_requested", "graceful": graceful})
        
        # --- Teleop 配置端点 ---
        
        @app.get("/api/teleop/config")
        async def get_teleop_config():
            '''获取 teleop 配置 + 实时状态'''
            return self._get_teleop_config()
        
        @app.post("/api/teleop/config", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def set_teleop_config(request: Request):
            '''更新 teleop 配置并热重载模块'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON body"}, status_code=400)
            result = self._set_teleop_config(body)
            if "error" not in result:
                logger.info(f"[API] Teleop config updated from {request.client.host if request.client else 'unknown'}")
                self._broadcast_ws({"type": "teleop_config_changed", **result})
            return JSONResponse(result, status_code=200 if "error" not in result else 400)
        
        # --- 音量控制端点 ---
        
        @app.get("/api/audio/volume")
        async def get_volume():
            '''获取当前系统音量'''
            return self._get_system_volume()
        
        @app.post("/api/audio/volume", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def set_volume(request: Request):
            '''设置系统音量 body: {"volume": 0-100} 或 {"mute": true/false}'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON body"}, status_code=400)
            result = self._set_system_volume(body)
            if "error" not in result:
                logger.info(f"[API] Volume set to {result.get('volume', '?')}% from {request.client.host if request.client else 'unknown'}")
                self._broadcast_ws({"type": "volume_changed", "volume": result.get("volume"), "muted": result.get("muted", False)})
            return JSONResponse(result, status_code=200 if "error" not in result else 400)
        
        # --- 事件中文别名端点 ---
        
        @app.get("/api/event_aliases")
        async def get_event_aliases():
            '''获取所有事件类型的中文别名映射'''
            return self._get_event_aliases()
        
        # --- 音频设备选择端点 ---
        
        @app.get("/api/audio/devices")
        async def get_audio_devices():
            '''列出所有可用音频输入/输出设备'''
            return self._get_audio_devices()
        
        @app.post("/api/audio/device", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def set_audio_device(request: Request):
            '''切换音频设备 body: {"type": "input"|"output", "device_id": int|str}'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON body"}, status_code=400)
            result = self._set_audio_device(body)
            status = 200 if "error" not in result else 400
            if "error" not in result:
                logger.info(f"[API] Audio device changed: {body}")
                self._broadcast_ws({"type": "audio_device_changed", "data": result})
            return JSONResponse(result, status_code=status)
        
        # --- 仿真平台端点 ---
        
        @app.post("/api/simulation/enter", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def enter_simulation(request: Request):
            '''进入仿真模式'''
            try:
                body = await request.json()
            except Exception:
                body = {}
            return JSONResponse(self._enter_simulation(body))
        
        @app.post("/api/simulation/exit", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def exit_simulation(request: Request):
            '''退出仿真模式'''
            return JSONResponse(self._exit_simulation())
        
        @app.post("/api/simulation/odometry", dependencies=[Depends(check_rate_limit)])
        async def sim_odometry(request: Request):
            '''注入仿真里程计数据'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON"}, status_code=400)
            return JSONResponse(self._inject_sim_odometry(body))
        
        @app.post("/api/simulation/lidar", dependencies=[Depends(check_rate_limit)])
        async def sim_lidar(request: Request):
            '''注入仿真 LiDAR 数据'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON"}, status_code=400)
            return JSONResponse(self._inject_sim_lidar(body))
        
        @app.post("/api/simulation/command", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def sim_command(request: Request):
            '''注入文本命令（走 LLM Agent 流水线）'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON"}, status_code=400)
            return JSONResponse(self._inject_sim_command(body))
        
        @app.get("/api/simulation/state")
        async def sim_state():
            '''获取仿真状态聚合数据'''
            return self._get_simulation_state()

        @app.get("/api/simulation/scene")
        async def sim_scene():
            '''获取仿真场景数据'''
            return JSONResponse(self._get_simulation_scene())

        @app.post("/api/simulation/scene", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def sim_scene_update(request: Request):
            '''更新仿真场景数据'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON"}, status_code=400)
            return JSONResponse(self._set_simulation_scene(body))

        @app.post("/api/simulation/reset", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def sim_reset(request: Request):
            '''重置仿真位姿/场景'''
            try:
                body = await request.json()
            except Exception:
                body = {}
            return JSONResponse(self._reset_simulation_scene(body))
        
        @app.post("/api/simulation/navigate", dependencies=[Depends(require_auth), Depends(check_rate_limit)])
        async def sim_navigate(request: Request):
            '''设置仿真导航目标点'''
            try:
                body = await request.json()
            except Exception:
                return JSONResponse({"error": "Invalid JSON"}, status_code=400)
            return JSONResponse(self._sim_navigate(body))
        
        @app.get("/api/simulation/map")
        async def sim_map():
            '''获取 SLAM 地图数据'''
            return JSONResponse(self._get_sim_map())
        
        # --- WebSocket 端点 ---
        
        @app.websocket("/ws")
        async def websocket_endpoint(ws: WebSocket):
            await ws.accept()
            with self._ws_clients_lock:
                self._ws_clients.add(ws)
            client_info = f"{ws.client.host}:{ws.client.port}" if ws.client else "unknown"
            logger.info(f"[WS] Client connected: {client_info}")
            
            try:
                # 发送欢迎消息
                await ws.send_json({
                    "type": "welcome",
                    "message": "Connected to AC_FS32 Monitor",
                    "timestamp": time.time(),
                    "auth_required": bool(self._api_key),
                })
                
                # 启动推送任务和心跳任务
                push_task = asyncio.create_task(self._push_loop(ws))
                ping_task = asyncio.create_task(self._ping_loop(ws))
                
                try:
                    # 接收客户端消息
                    while True:
                        data = await ws.receive_text()
                        # 消息大小限制
                        if len(data) > self._ws_max_message_size:
                            await ws.send_json({
                                "type": "error",
                                "code": "MESSAGE_TOO_LARGE",
                                "message": f"Message exceeds {self._ws_max_message_size} bytes limit"
                            })
                            continue
                        await self._handle_ws_message(ws, data)
                finally:
                    push_task.cancel()
                    ping_task.cancel()
                    
            except WebSocketDisconnect:
                logger.info(f"[WS] Client disconnected: {client_info}")
            except Exception as e:
                logger.debug(f"[WS] Error: {e}")
            finally:
                with self._ws_clients_lock:
                    self._ws_clients.discard(ws)
                    self._sim_ws_clients.discard(ws)
        
        @app.websocket("/ws/fitness")
        async def websocket_fitness(ws: WebSocket):
            await ws.accept()
            with self._fitness_ws_clients_lock:
                self._fitness_ws_clients.add(ws)
            client_info = f"{ws.client.host}:{ws.client.port}" if ws.client else "unknown"
            logger.info(f"[WS] Fitness client connected: {client_info}")
            
            try:
                await ws.send_json({
                    "type": "welcome",
                    "channel": "fitness",
                    "timestamp": time.time()
                })
                
                ping_task = asyncio.create_task(self._ping_loop(ws))
                try:
                    while True:
                        data = await ws.receive_text()
                        if len(data) > self._ws_max_message_size:
                            await ws.send_json({
                                "type": "error",
                                "code": "MESSAGE_TOO_LARGE",
                                "message": f"Message exceeds limit"
                            })
                            continue
                        await self._handle_fitness_ws_message(ws, data)
                finally:
                    ping_task.cancel()
            except WebSocketDisconnect:
                logger.info(f"[WS] Fitness client disconnected: {client_info}")
            except Exception as e:
                logger.debug(f"[WS] Fitness error: {e}")
            finally:
                with self._fitness_ws_clients_lock:
                    self._fitness_ws_clients.discard(ws)
        
        # --- 静态文件 ---
        web_dir = Path(__file__).parent.parent / "web"
        if web_dir.exists():
            @app.get("/")
            async def index():
                return FileResponse(web_dir / "index.html")
            
            app.mount("/static", StaticFiles(directory=str(web_dir)), name="static")
        
        return app
    
    # ============ WebSocket 推送 ============
    
    async def _push_loop(self, ws: WebSocket):
        '''定期推送系统数据'''
        while self._running:
            try:
                data = self._collect_system_data()
                await ws.send_json(data)
                await asyncio.sleep(self.update_interval)
            except (WebSocketDisconnect, ConnectionError):
                break
            except Exception as e:
                logger.error(f"[Monitor] Push loop error: {e}")
                await asyncio.sleep(1.0)
    
    async def _ping_loop(self, ws: WebSocket):
        '''WebSocket 心跳: 定期发送 ping 帧'''
        while self._running:
            try:
                await asyncio.sleep(self._ws_ping_interval)
                await ws.send_json({"type": "ping", "timestamp": time.time()})
            except (WebSocketDisconnect, ConnectionError):
                break
            except Exception:
                break
    
    async def _handle_ws_message(self, websocket: WebSocket, raw: str):
        '''处理客户端 WebSocket 消息'''
        try:
            msg = json.loads(raw)
            cmd = msg.get("command")
            
            if cmd == "pong":
                return
            elif cmd == "publish_event":
                try:
                    result = self._handle_publish_event(msg)
                    await websocket.send_json({"type": "command_result", "command": cmd, **result})
                except Exception as e:
                    logger.error(f"[WS] Error publishing event: {e}")
                    await websocket.send_json({"type": "error", "code": "PUBLISH_FAILED", "message": str(e)})
            elif cmd == "module_action":
                try:
                    result = self._handle_module_action(
                        msg.get("action", ""),
                        msg.get("module_name", "")
                    )
                    await websocket.send_json({"type": "command_result", "command": cmd, **result})
                except Exception as e:
                    logger.error(f"[WS] Error handling action: {e}")
                    await websocket.send_json({"type": "error", "code": "ACTION_FAILED", "message": str(e)})
            elif cmd == "workflow_execute":
                try:
                    result = self._handle_workflow_execute(msg.get("workflow_id", ""))
                    await websocket.send_json({"type": "command_result", "command": cmd, **result})
                except Exception as e:
                    logger.error(f"[WS] Error executing workflow: {e}")
                    await websocket.send_json({"type": "error", "code": "ACTION_FAILED", "message": str(e)})
            elif cmd == "workflow_abort":
                try:
                    result = self._handle_workflow_abort()
                    await websocket.send_json({"type": "command_result", "command": cmd, **result})
                except Exception as e:
                    logger.error(f"[WS] Error aborting workflow: {e}")
                    await websocket.send_json({"type": "error", "code": "ACTION_FAILED", "message": str(e)})
            elif cmd == "subscribe_simulation":
                # 标记此客户端订阅仿真事件聚合推送
                if not hasattr(websocket, '_sim_subscribed'):
                    websocket._sim_subscribed = True
                with self._ws_clients_lock:
                    self._sim_ws_clients.add(websocket)
                await websocket.send_json({"type": "command_result", "command": cmd, "status": "subscribed"})
            elif cmd == "unsubscribe_simulation":
                with self._ws_clients_lock:
                    self._sim_ws_clients.discard(websocket)
                await websocket.send_json({"type": "command_result", "command": cmd, "status": "unsubscribed"})
            else:
                await websocket.send_json({"type": "error", "code": "UNKNOWN_COMMAND", "message": f"Unknown command: {cmd}"})
        except json.JSONDecodeError:
            await websocket.send_json({"type": "error", "code": "INVALID_JSON", "message": "Invalid JSON"})
        except Exception as e:
            logger.error(f"[WS] Error handling message: {e}")
    
    async def _handle_fitness_ws_message(self, websocket: WebSocket, raw: str):
        '''处理 Fitness WebSocket 客户端消息（已归档）'''
        try:
            msg = json.loads(raw)
            cmd = msg.get("command")
            if cmd == "pong":
                return
            else:
                await websocket.send_json({
                    "type": "nak",
                    "command": cmd,
                    "error": "fitness channel archived; situp_counter has been moved to bak",
                })
        except json.JSONDecodeError:
            await websocket.send_json({"type": "error", "code": "INVALID_JSON", "message": "Invalid JSON"})
        except Exception as e:
            logger.error(f"[WS] Fitness message error: {e}")
    
    # ============ 事件记录 ============
    
    def _on_any_event(self, event):
        '''记录事件到历史，并实时推送到 WebSocket 客户端'''
        from core.event_envelope import normalize_event

        event_type_name = type(event).__name__
        envelope = normalize_event(event)
        event_info = envelope.to_dict()

        # 捕获事件的可序列化字段
        for k, v in event_info.get('payload', {}).items():
            event_info[k] = v
        
        # 添加订阅者信息（哪些 handler 会处理此事件）
        event_class = type(event)
        subscribers = self.event_bus.get_subscribers()
        handlers = []
        for et, hs in subscribers.items():
            if issubclass(event_class, et) or et == event_class:
                handlers.extend(getattr(h, '__name__', str(h)) for h in hs)
        event_info['handlers'] = handlers
        
        # 更新事件统计计数
        with self._event_stats_lock:
            self._event_total_count += 1
            self._event_type_counts[event_type_name] = self._event_type_counts.get(event_type_name, 0) + 1
            if 'error' in event_type_name.lower() or 'fatal' in event_type_name.lower():
                self._event_error_count += 1
        
        with self._event_history_lock:
            self._event_history.append(event_info)
            # 数量限制
            if len(self._event_history) > self._max_history:
                excess = len(self._event_history) - self._max_history
                del self._event_history[:excess]
            # 内存估算限制 (~1MB)
            if len(self._event_history) > 50:
                try:
                    sample_size = sys.getsizeof(json.dumps(self._event_history[-1]))
                    total_est = sample_size * len(self._event_history)
                    if total_est > 1048576:
                        trim = len(self._event_history) // 4
                        del self._event_history[:trim]
                except Exception:
                    pass
        
        # 实时推送到 WebSocket 客户端
        self._push_event_to_clients(event_info)
        
    # ============ 实时事件推送 ============ 
    
    def _push_event_to_clients(self, event_info: dict) -> None:
        '''
        :brief 实时推送单个事件到所有 WebSocket 客户端
        '''
        with self._ws_clients_lock:
            if not self._ws_clients:
                return
        
        msg = {"type": "event", "data": event_info}
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._broadcast_to_ws(msg),
                self._loop
            )
    
    async def _broadcast_to_ws(self, msg: dict) -> None:
        '''发送消息到所有主 WebSocket 客户端'''
        with self._ws_clients_lock:
            clients = self._ws_clients.copy()
        dead = []
        for ws in clients:
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        if dead:
            with self._ws_clients_lock:
                for ws in dead:
                    self._ws_clients.discard(ws)
    
    # ============ 数据收集 ============
    
    def _broadcast_fitness_event(self, event_info: dict) -> None:
        '''
        :brief 广播健身事件到 Fitness WebSocket 客户端
        :param event_info: 序列化的事件数据
        '''
        with self._fitness_ws_clients_lock:
            clients = self._fitness_ws_clients.copy()
        
        if not clients:
            return
        
        msg = {"type": "fitness_update", "data": event_info}
        
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._send_to_fitness_clients(clients, msg),
                self._loop
            )
    
    async def _send_to_fitness_clients(self, clients: set, msg: dict) -> None:
        '''发送消息到所有 Fitness WebSocket 客户端'''
        dead = []
        for ws in clients:
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        if dead:
            with self._fitness_ws_clients_lock:
                for ws in dead:
                    self._fitness_ws_clients.discard(ws)
    
    # ============ 原有数据收集 ============
    
    def _collect_system_data(self) -> dict:
        with self._event_history_lock:
            recent_events = self._event_history[-30:]
        return {
            'type': 'system_data',
            'timestamp': time.time(),
            'event_subscribers': self._get_event_subscribers(),
            'states': self._get_states(),
            'databuffer': self._get_databuffer_status(),
            'streams': self._get_stream_stats(),
            'event_history': recent_events,
            'performance': self._get_performance(),
        }
    
    def _get_event_subscribers(self) -> dict:
        result = {}
        for event_type, handlers in self.event_bus.get_subscribers().items():
            result[event_type.__name__] = [
                getattr(h, '__name__', str(h)) for h in handlers
            ]
        return result
    
    def _get_states(self) -> dict:
        states = {}
        for key in self.state_store.keys():
            value = self.state_store.get(key)
            try:
                json.dumps(value)
                states[key] = value
            except (TypeError, ValueError):
                states[key] = str(value)
        return states
    
    def _get_databuffer_status(self) -> dict:
        ids = self.data_buffer.list_ids()
        items = []
        for data_id in ids[:50]:
            try:
                meta = self.data_buffer.get_metadata(data_id)
                items.append({
                    'id': data_id,
                    'metadata': meta,
                    'status': 'available' if self.data_buffer.exists(data_id) else 'released'
                })
            except Exception as e:
                items.append({'id': data_id, 'status': 'error', 'error': str(e)})
        return {'total_count': len(ids), 'items': items}
    
    def _get_stream_stats(self) -> dict:
        stats = {}
        for name, channel in self.channels.items():
            stats[name] = channel.get_stats()
        return stats
    
    def _get_modules(self) -> dict:
        '''获取全部子模块信息（含启用、禁用、事件订阅、状态键、中文别名）'''
        modules = {}
        mc = self._main_controller
        
        # 收集所有已启用并加载的模块
        if mc and hasattr(mc, 'submodules'):
            for name, instance in mc.submodules.items():
                running = getattr(instance, '_running', False)
                class_name = type(instance).__name__
                module_info = {
                    'name': name,
                    'alias': self._MODULE_ALIASES.get(name, ''),
                    'running': running,
                    'class': class_name,
                    'enabled': True,
                    'auto_start': True,
                }
                
                # 从 EventBus 获取该模块订阅的事件
                subscribed_events = []
                if self.event_bus:
                    subscribers = self.event_bus.get_subscribers()
                    for event_cls, handlers in subscribers.items():
                        for h in handlers:
                            handler_module = self._infer_handler_module(h)
                            if handler_module == name or handler_module == class_name:
                                subscribed_events.append(event_cls.__name__)
                module_info['events_subscribed'] = sorted(set(subscribed_events))
                modules[name] = module_info
        
        # 收集所有禁用模块的完整信息
        if mc and hasattr(mc, 'submodule_configs'):
            for name, cfg in mc.submodule_configs.items():
                if name not in modules:
                    modules[name] = {
                        'name': name,
                        'alias': self._MODULE_ALIASES.get(name, ''),
                        'running': False,
                        'class': cfg.get('class', ''),
                        'enabled': cfg.get('enabled', False),
                        'auto_start': cfg.get('auto_start', False),
                        'module_path': cfg.get('module', ''),
                        'events_subscribed': [],
                    }
        
        return {"modules": modules, "module_aliases": self._MODULE_ALIASES}
    
    def _get_event_types(self) -> list:
        '''
        :brief 扫描所有 Event 子类，返回类型定义和字段信息 (带 30s 缓存)
        :desc 增强版: 包含字段描述、分类、枚举值、范围、docstring
              用于前端自动生成动态表单
        '''
        now = time.time()
        if self._event_types_cache is not None and (now - self._event_types_cache_time) < self._event_types_cache_ttl:
            return self._event_types_cache
        
        from core.EventBus import Event
        
        result = []
        seen = set()
        base_fields = {'source', 'event_id', 'timestamp'}
        
        # 模块路径 -> 分类映射
        category_map = {
            'lifecycle': 'lifecycle',
            'hardware': 'hardware',
            'errors': 'error',
            'workflow': 'workflow',
            'controller': 'behavior',
            'voice_recognition': 'ai',
            'wakeup_word': 'ai',
            'text_to_speech': 'ai',
            'perception_fusion': 'vision',
            'navigation': 'navigation',
            'interaction': 'interaction',
        }
        
        def infer_category(module_path: str) -> str:
            '''从模块路径推断事件分类'''
            for key, cat in category_map.items():
                if key in module_path:
                    return cat
            if 'pub.event' in module_path or 'pub/event' in module_path:
                parts = module_path.split('.')
                if len(parts) > 0:
                    last = parts[-1]
                    if last in category_map:
                        return category_map[last]
            return 'general'
        
        def extract_field_description(cls, field_name: str) -> str:
            '''从源码注释提取字段描述'''
            try:
                import inspect
                source = inspect.getsource(cls)
                for line in source.split('\n'):
                    stripped = line.strip()
                    if stripped.startswith(f'{field_name}') and '#' in stripped:
                        comment = stripped.split('#', 1)[1].strip()
                        return comment
            except Exception:
                pass
            return ''
        
        def extract_field_meta(cls, field_name: str, type_str: str) -> dict:
            '''提取字段元数据: 范围、枚举等'''
            meta = {}
            desc = extract_field_description(cls, field_name)
            if desc:
                meta['description'] = desc
            
            # 数值类型: 尝试从描述/命名推断范围
            if type_str in ('float', 'int'):
                if 'speed' in field_name.lower():
                    meta['min'] = -1.0
                    meta['max'] = 1.0
                    meta['step'] = 0.1
                elif 'angle' in field_name.lower() or 'direction' in field_name.lower():
                    meta['min'] = -180.0
                    meta['max'] = 180.0
                    meta['step'] = 1.0
                elif 'duration' in field_name.lower() or 'timeout' in field_name.lower():
                    meta['min'] = 0
                    meta['max'] = 300
                    meta['step'] = 1
                elif 'count' in field_name.lower() or 'num' in field_name.lower():
                    meta['min'] = 0
                    meta['max'] = 100
                    meta['step'] = 1
            
            # bool 类型标记
            if type_str == 'bool':
                meta['widget'] = 'toggle'
            
            return meta
        
        def scan(cls):
            for sub in cls.__subclasses__():
                if sub.__name__ in seen:
                    continue
                seen.add(sub.__name__)
                
                fields = []
                if dataclasses.is_dataclass(sub):
                    for f in dataclasses.fields(sub):
                        if f.name in base_fields:
                            continue
                        simplified_type = self._simplify_type(f.type)
                        field_info = {
                            'name': f.name,
                            'type': simplified_type,
                            'raw_type': str(f.type),
                        }
                        if f.default is not dataclasses.MISSING:
                            try:
                                json.dumps(f.default)
                                field_info['default'] = f.default
                            except (TypeError, ValueError):
                                field_info['default'] = str(f.default)
                        elif f.default_factory is not dataclasses.MISSING:
                            try:
                                val = f.default_factory()
                                json.dumps(val)
                                field_info['default'] = val
                            except Exception:
                                field_info['default'] = '[]'
                        
                        # 字段元数据 (描述/范围/枚举)
                        meta = extract_field_meta(sub, f.name, simplified_type)
                        field_info.update(meta)
                        
                        # 标记是否必填 (无默认值 = 必填)
                        field_info['required'] = (
                            f.default is dataclasses.MISSING and
                            f.default_factory is dataclasses.MISSING
                        )
                        
                        fields.append(field_info)
                
                # 检查是否有订阅者
                subscribers = self.event_bus.get_subscribers()
                has_subscribers = any(
                    et.__name__ == sub.__name__ for et in subscribers
                )
                subscriber_count = sum(
                    len(handlers) for et, handlers in subscribers.items()
                    if et.__name__ == sub.__name__
                )
                
                # 事件分类
                module_path = sub.__module__ or ''
                category = infer_category(module_path)
                
                # 提取 docstring
                docstring = ''
                if sub.__doc__:
                    docstring = sub.__doc__.strip().split('\n')[0]
                
                # 继承链
                parents = [
                    c.__name__ for c in sub.__mro__[1:]
                    if c is not object and issubclass(c, Event)
                ]
                
                result.append({
                    'name': sub.__name__,
                    'module': module_path,
                    'category': category,
                    'description': docstring,
                    'fields': fields,
                    'has_subscribers': has_subscribers,
                    'subscriber_count': subscriber_count,
                    'parents': parents,
                })
                scan(sub)
        
        scan(Event)
        result.sort(key=lambda x: (x['category'], x['name']))
        
        # 更新缓存
        self._event_types_cache = result
        self._event_types_cache_time = time.time()
        
        return result
    
    def _simplify_type(self, type_hint) -> str:
        '''将 Python 类型注解简化为前端可用的类型字符串'''
        type_str = str(type_hint)
        if 'float' in type_str:
            return 'float'
        elif 'int' in type_str:
            return 'int'
        elif 'bool' in type_str:
            return 'bool'
        elif 'str' in type_str:
            return 'str'
        elif 'list' in type_str.lower() or 'List' in type_str:
            return 'list'
        elif 'dict' in type_str.lower() or 'Dict' in type_str:
            return 'dict'
        elif 'Optional' in type_str:
            inner = type_str.replace('typing.Optional[', '').rstrip(']')
            return self._simplify_type(inner)
        return 'str'
    
    def _get_telemetry_summary(self) -> dict:
        '''获取归一化遥测摘要'''
        from core.pub.states.telemetry import (
            KEY_TELEMETRY_BATTERY,
            KEY_TELEMETRY_CAMERA,
            KEY_TELEMETRY_HEALTH,
            KEY_TELEMETRY_IMU,
            KEY_TELEMETRY_LAST_ACTION,
            KEY_TELEMETRY_LAST_CONTROL,
            KEY_TELEMETRY_LIDAR,
            KEY_TELEMETRY_MAP,
            KEY_TELEMETRY_POSE,
        )

        ss = self.state_store
        source_mode = self._get_current_source_mode()
        return {
            "source_mode": source_mode,
            "pose": ss.get(KEY_TELEMETRY_POSE, {}),
            "battery": ss.get(KEY_TELEMETRY_BATTERY, {}),
            "imu": ss.get(KEY_TELEMETRY_IMU, {}),
            "health": ss.get(KEY_TELEMETRY_HEALTH, {}),
            "camera": ss.get(KEY_TELEMETRY_CAMERA, {}),
            "lidar": ss.get(KEY_TELEMETRY_LIDAR, {}),
            "map": ss.get(KEY_TELEMETRY_MAP, {}),
            "last_action": ss.get(KEY_TELEMETRY_LAST_ACTION, {}),
            "last_control": ss.get(KEY_TELEMETRY_LAST_CONTROL, {}),
        }

    def _get_task_trace(self, limit: int = 80) -> dict:
        '''获取归一化任务轨迹'''
        from core.monitor_trace import build_task_trace

        with self._event_history_lock:
            events = list(self._event_history)
        return build_task_trace(events, limit=limit)

    def _get_hal_status(self) -> dict:
        '''获取 HAL 设备状态'''
        devices = {}
        mc = self._main_controller
        if not mc:
            return {"devices": devices}
        
        # Camera
        cam = getattr(mc, 'camera', None)
        if cam:
            devices['camera'] = {
                'available': True,
                'device': getattr(cam, 'device_path', str(getattr(cam, '_device', '?'))),
                'resolution': f"{getattr(cam, '_width', '?')}x{getattr(cam, '_height', '?')}",
                'fps': getattr(cam, '_fps', '?'),
                'running': getattr(cam, '_running', False),
            }
        else:
            devices['camera'] = {'available': False}
        
        # Microphone
        mic = getattr(mc, 'mic', None)
        if mic:
            devices['microphone'] = {
                'available': True,
                'device': getattr(mic, '_device_name', 'default'),
                'sample_rate': getattr(mic, '_rate', '?'),
                'running': getattr(mic, '_running', False),
            }
        else:
            devices['microphone'] = {'available': False}
        
        # Speaker
        spk = getattr(mc, 'speaker', None)
        if spk:
            devices['speaker'] = {
                'available': True,
                'device': getattr(spk, '_device_name', 'default'),
                'sample_rate': getattr(spk, '_rate', '?'),
                'running': getattr(spk, '_running', False),
            }
        else:
            devices['speaker'] = {'available': False}
        
        # Motor Driver
        motor = getattr(mc, 'motor_driver', None)
        if motor:
            devices['motor_driver'] = {
                'available': True,
                'device': getattr(motor, '_port', '?'),
                'baudrate': getattr(motor, '_baudrate', '?'),
                'connected': getattr(motor, '_connected', False),
            }
        else:
            devices['motor_driver'] = {'available': False}
        
        # LiDAR
        lidar = getattr(mc, 'lidar', None)
        if lidar:
            devices['lidar'] = {
                'available': True,
                'device': getattr(lidar, '_port', '?'),
                'type': getattr(lidar, '_lidar_type', '?'),
                'running': getattr(lidar, '_running', False),
            }
        else:
            devices['lidar'] = {'available': False}
        
        return {"devices": devices}
    
    def _get_performance(self) -> dict:
        '''获取系统性能指标'''
        data = {
            'cpu_percent': 0,
            'memory_percent': 0,
            'uptime_seconds': round(time.time() - self._start_time),
        }
        if _PSUTIL_AVAILABLE:
            mem = psutil.virtual_memory()
            data['cpu_percent'] = psutil.cpu_percent(interval=None)
            data['memory_percent'] = mem.percent
            data['memory'] = {
                'total_mb': round(mem.total / 1024 / 1024),
                'used_mb': round(mem.used / 1024 / 1024),
                'percent': mem.percent,
            }
        return data
    
    # ============ 事件流图 ============
    
    def _get_event_flow(self) -> dict:
        '''
        :brief 构建模块-事件订阅拓扑图数据
        :desc 从 EventBus 订阅者和子模块注册表构建模块间事件流图
              用于前端可视化展示模块依赖和事件流转
        '''
        from core.EventBus import Event
        
        modules = {}  # module_name -> {events_published, events_subscribed}
        edges = []    # [{source, target, event_type}]
        event_nodes = {}  # event_name -> {category, subscriber_count}
        
        # 1. 从 EventBus 订阅者构建订阅关系
        subscribers = self.event_bus.get_subscribers()
        for event_cls, handlers in subscribers.items():
            event_name = event_cls.__name__
            if event_name == 'Event':
                continue
            
            for handler in handlers:
                # 尝试推断 handler 所属模块
                module_name = self._infer_handler_module(handler)
                if module_name not in modules:
                    modules[module_name] = {
                        'name': module_name,
                        'events_subscribed': [],
                        'events_published': [],
                        'status': 'unknown',
                    }
                if event_name not in modules[module_name]['events_subscribed']:
                    modules[module_name]['events_subscribed'].append(event_name)
                
                if event_name not in event_nodes:
                    event_nodes[event_name] = {
                        'name': event_name,
                        'subscriber_count': 0,
                        'category': self._infer_event_category(event_cls),
                    }
                event_nodes[event_name]['subscriber_count'] += 1
        
        # 2. 从子模块注册表获取模块状态
        mc = self._main_controller
        if mc and hasattr(mc, '_submodules'):
            for name, mod in mc._submodules.items():
                if name not in modules:
                    modules[name] = {
                        'name': name,
                        'events_subscribed': [],
                        'events_published': [],
                        'status': 'running',
                    }
                else:
                    modules[name]['status'] = 'running'
        
        # 3. 核心模块
        core_modules = ['MainController', 'MonitorAPI', 'WorkflowEngine']
        for cm in core_modules:
            if cm not in modules:
                modules[cm] = {
                    'name': cm,
                    'events_subscribed': [],
                    'events_published': [],
                    'status': 'core',
                }
        
        # 4. 从事件历史推断发布关系
        with self._event_history_lock:
            history_snapshot = list(self._event_history)
        for record in history_snapshot:
            event_name = record.get('type', '')
            source = record.get('source', '')
            if source and event_name:
                source_module = source.split('.')[0] if '.' in source else source
                if source_module not in modules:
                    modules[source_module] = {
                        'name': source_module,
                        'events_subscribed': [],
                        'events_published': [],
                        'status': 'unknown',
                    }
                if event_name not in modules[source_module]['events_published']:
                    modules[source_module]['events_published'].append(event_name)
        
        # 5. 构建边 (发布者 -> 事件 -> 订阅者)
        for module_name, info in modules.items():
            for event_name in info.get('events_published', []):
                # 找到该事件的所有订阅者
                for other_name, other_info in modules.items():
                    if event_name in other_info.get('events_subscribed', []):
                        edges.append({
                            'source': module_name,
                            'target': other_name,
                            'event_type': event_name,
                        })
        
        return {
            'modules': list(modules.values()),
            'events': list(event_nodes.values()),
            'edges': edges,
        }
    
    def _infer_handler_module(self, handler) -> str:
        '''从事件处理函数推断所属模块名'''
        # 方法绑定到实例
        if hasattr(handler, '__self__'):
            obj = handler.__self__
            cls_name = obj.__class__.__name__
            # 子模块有 module_name 属性
            if hasattr(obj, 'module_name'):
                return obj.module_name
            return cls_name
        # 普通函数
        if hasattr(handler, '__qualname__'):
            parts = handler.__qualname__.split('.')
            if len(parts) > 1:
                return parts[0]
        if hasattr(handler, '__module__'):
            return handler.__module__.split('.')[-1]
        return 'unknown'
    
    def _infer_event_category(self, event_cls) -> str:
        '''从事件类推断分类'''
        module_path = getattr(event_cls, '__module__', '') or ''
        category_map = {
            'lifecycle': 'lifecycle', 'hardware': 'hardware',
            'errors': 'error', 'workflow': 'workflow',
            'controller': 'behavior', 'voice': 'ai',
            'wakeup': 'ai', 'tts': 'ai', 'text_to_speech': 'ai',
            'perception': 'vision', 'navigation': 'navigation',
        }
        for key, cat in category_map.items():
            if key in module_path:
                return cat
        return 'general'
    
    # ============ 工作流管理 ============
    
    def _get_workflow_engine(self):
        '''获取 WorkflowEngine 实例'''
        mc = self._main_controller
        if mc and hasattr(mc, 'workflow_engine'):
            return mc.workflow_engine
        return None

    def _get_simulation_runtime(self):
        '''获取仿真运行时子模块'''
        mc = self._main_controller
        if mc and hasattr(mc, 'submodules'):
            return mc.submodules.get("simulation_runtime")
        return None

    def _get_platform_snapshot(self) -> dict:
        '''获取物理/生效平台快照，优先以 MainController 语义为准。'''
        ss = self.state_store
        physical = ss.get("system.physical_platform", ss.get("system.platform", 0))
        effective = ss.get("system.effective_platform", ss.get("system.platform", physical))

        mc = self._main_controller
        if mc:
            if hasattr(mc, "get_physical_platform"):
                physical = mc.get_physical_platform()
            if hasattr(mc, "get_effective_platform"):
                effective = mc.get_effective_platform()

        return {
            "physical_platform": physical,
            "effective_platform": effective,
        }

    def _sync_platform_state_snapshot(self, active: bool, platform_type: str = "") -> None:
        '''
        :brief 同步平台状态键
        :desc 作为仿真进入/退出时的保底同步，避免事件未送达时出现半更新状态。
        '''
        from core.pub.states.system import (
            KEY_SYSTEM_EFFECTIVE_PLATFORM,
            KEY_SYSTEM_PHYSICAL_PLATFORM,
            KEY_SYSTEM_PLATFORM,
            PLATFORM_KEY_TO_CONST,
        )

        snapshot = self._get_platform_snapshot()
        physical = int(snapshot["physical_platform"])
        effective = physical if not active else PLATFORM_KEY_TO_CONST.get(platform_type, physical)

        self.state_store.set(KEY_SYSTEM_PHYSICAL_PLATFORM, physical)
        self.state_store.set(KEY_SYSTEM_EFFECTIVE_PLATFORM, effective)
        self.state_store.set(KEY_SYSTEM_PLATFORM, effective)
    
    def _get_workflows(self) -> list:
        '''列出所有已注册的工作流'''
        engine = self._get_workflow_engine()
        if not engine:
            return []
        return engine.get_workflows()
    
    def _get_workflow_detail(self, workflow_id: str) -> dict:
        '''获取工作流详细定义'''
        engine = self._get_workflow_engine()
        if not engine:
            return None
        return engine.get_workflow_detail(workflow_id)
    
    def _get_workflow_running(self) -> dict:
        '''获取当前运行中的工作流状态'''
        engine = self._get_workflow_engine()
        if not engine:
            return {'running': False, 'status': 'unavailable'}
        
        status = engine.get_running_status()
        return {
            'running': status.get('status') == 'running',
            'workflow_id': status.get('workflow_id', ''),
            'workflow_name': status.get('workflow_name', ''),
            'status': status.get('status', 'idle'),
            'steps': status.get('steps', {}),
            'log': status.get('log', []),
        }
    
    def _handle_workflow_execute(self, workflow_id: str) -> dict:
        '''触发执行指定工作流'''
        if not workflow_id:
            return {"error": "workflow_id is required"}
        
        engine = self._get_workflow_engine()
        if not engine:
            return {"error": "WorkflowEngine not available"}
        
        try:
            success, message = engine.execute(workflow_id)
            if success:
                return {"success": True, "message": message}
            else:
                return {"error": message}
        except Exception as e:
            return {"error": str(e)}
    
    def _handle_workflow_abort(self) -> dict:
        '''中止当前运行的工作流'''
        engine = self._get_workflow_engine()
        if not engine:
            return {"error": "WorkflowEngine not available"}
        
        try:
            success, message = engine.abort()
            if success:
                return {"success": True, "message": message}
            else:
                return {"error": message}
        except Exception as e:
            return {"error": str(e)}
    
    # ============ 事件发布 ============
    
    def _handle_publish_event(self, body: dict) -> dict:
        '''通过 REST/WS 发布事件'''
        event_type_name = body.get("event_type", "")
        params = body.get("params", {})
        
        if not event_type_name:
            return {"error": "event_type is required"}
        
        # 在已注册的事件类型中查找
        event_class = self.event_bus.find_event_class(event_type_name)
        
        if event_class is None:
            return {"error": f"Unknown event type: {event_type_name}"}
        
        try:
            event = event_class(**params)
            event.source = "monitor_api"
            self.event_bus.publish(event)
            return {"status": "ok", "event_type": event_type_name}
        except Exception as e:
            return {"error": str(e)}
    
    def _handle_module_action(self, action: str, module_name: str) -> dict:
        '''子模块控制：start/stop/reload'''
        if action not in ("start", "stop", "reload"):
            return {"error": f"Unknown action: {action}"}
        
        if action == "reload":
            from core.pub.event.lifecycle import SubmoduleReloadRequestEvent
            self.event_bus.publish(SubmoduleReloadRequestEvent(module_name=module_name))
            return {"status": "ok", "action": "reload", "module": module_name}
        
        # start / stop
        mc = self._main_controller
        if not mc or not hasattr(mc, 'submodules'):
            return {"error": "MainController not available"}
        
        instance = mc.submodules.get(module_name)
        if not instance:
            return {"error": f"Module not found: {module_name}"}
        
        try:
            if action == "start":
                if hasattr(instance, 'start'):
                    instance.start()
                    return {"status": "ok", "action": "start", "module": module_name}
                return {"error": f"Module '{module_name}' has no start() method"}
            elif action == "stop":
                if hasattr(instance, 'stop'):
                    instance.stop()
                    return {"status": "ok", "action": "stop", "module": module_name}
                return {"error": f"Module '{module_name}' has no stop() method"}
        except Exception as e:
            return {"error": f"Failed to {action} module '{module_name}': {e}"}
    
    # ============ 注册表 API ============
    
    def _get_configs(self) -> dict:
        '''获取所有配置文件信息'''
        result = {'configs': []}
        try:
            from core.ConfigManager import ConfigManager
            cm = ConfigManager.get_instance()
            config_names = cm.list_configs()
            for name in sorted(config_names):
                info = {'name': name, 'exists': cm.exists(name)}
                try:
                    version = cm.get_version(name)
                    info['version'] = version
                except Exception:
                    info['version'] = None
                try:
                    data = cm.load(name)
                    info['keys'] = sorted(data.keys()) if isinstance(data, dict) else []
                    info['size'] = len(json.dumps(data, default=str))
                except Exception:
                    info['keys'] = []
                    info['size'] = 0
                result['configs'].append(info)
        except Exception as e:
            logger.debug(f"[API] Failed to get configs: {e}")
        return result
    
    def _get_models(self) -> dict:
        '''获取所有注册模型信息'''
        result = {'models': []}
        try:
            from core.ModelManager import ModelManager
            mm = ModelManager.get_instance()
            model_names = mm.get_model_list()
            for name in sorted(model_names):
                info = {'name': name}
                try:
                    info['default_size'] = mm.get_default_size(name)
                except Exception:
                    info['default_size'] = None
                try:
                    info['supported_sizes'] = mm.get_supported_sizes(name)
                except Exception:
                    info['supported_sizes'] = []
                try:
                    model_dir = mm.get_model_dir(name)
                    info['directory'] = str(model_dir) if model_dir else None
                    info['dir_exists'] = model_dir.exists() if model_dir else False
                except Exception:
                    info['directory'] = None
                    info['dir_exists'] = False
                try:
                    verified = mm.verify_model(name)
                    info['verified'] = verified
                except Exception:
                    info['verified'] = False
                result['models'].append(info)
        except Exception as e:
            logger.debug(f"[API] Failed to get models: {e}")
        return result
    
    def _get_subscribers_by_module(self) -> dict:
        '''按模块维度组织的事件订阅关系'''
        module_subs = {}
        if not self.event_bus:
            return {'modules': module_subs}
        
        subscribers = self.event_bus.get_subscribers()
        for event_cls, handlers in subscribers.items():
            event_name = event_cls.__name__
            for handler in handlers:
                module_name = self._infer_handler_module(handler)
                if module_name not in module_subs:
                    module_subs[module_name] = {
                        'name': module_name,
                        'subscriptions': [],
                    }
                module_subs[module_name]['subscriptions'].append({
                    'event': event_name,
                    'handler': getattr(handler, '__name__', str(handler)),
                })
        
        # 排序
        for mod in module_subs.values():
            mod['subscriptions'].sort(key=lambda x: x['event'])
        
        return {'modules': module_subs}
    
    def _get_event_statistics(self) -> dict:
        '''事件统计: 总数/按类型/错误数/Top事件'''
        with self._event_stats_lock:
            counts_copy = dict(self._event_type_counts)
            total = self._event_total_count
            errors = self._event_error_count
        
        # Top 10 事件类型
        sorted_types = sorted(counts_copy.items(), key=lambda x: x[1], reverse=True)
        top_events = [{'type': t, 'count': c} for t, c in sorted_types[:10]]
        
        return {
            'total_events': total,
            'error_count': errors,
            'type_count': len(counts_copy),
            'events_per_type': counts_copy,
            'top_events': top_events,
        }

    def _get_event_runtime_diagnostics(self) -> dict:
        '''事件运行时诊断'''
        diagnostics = {
            'handler_diagnostics': self.event_bus.get_handler_diagnostics()
            if hasattr(self.event_bus, 'get_handler_diagnostics') else [],
            'event_runtime': None,
        }
        if self._main_controller is not None:
            module = getattr(self._main_controller, 'submodules', {}).get('event_runtime')
            if module is not None and hasattr(module, 'get_diagnostics'):
                diagnostics['event_runtime'] = module.get_diagnostics()
        return diagnostics

    def _get_capabilities(self) -> dict:
        '''能力矩阵'''
        try:
            from core.capability_manifest import load_default_manifest
            manifest = load_default_manifest()
            platform = self._get_effective_platform()
            source_mode = self._get_current_source_mode()
            return {
                'version': manifest.version,
                'source_mode': source_mode,
                'production_source': manifest.is_production_source(source_mode),
                'capabilities': manifest.evaluate_all(self.state_store, platform, source_mode),
            }
        except Exception as e:
            logger.error(f"[Capabilities] load failed: {e}")
            return {'error': str(e)}

    def _get_action_registry(self) -> dict:
        '''动作目录'''
        try:
            from core.action_registry import load_default_registry
            from core.capability_manifest import load_default_manifest
            registry = load_default_registry()
            manifest = load_default_manifest()
            platform = self._get_effective_platform()
            source_mode = self._get_current_source_mode()
            return {
                'version': registry.version,
                'source_mode': source_mode,
                'actions': registry.evaluate_actions(manifest, self.state_store, platform, source_mode),
            }
        except Exception as e:
            logger.error(f"[ActionRegistry] load failed: {e}")
            return {'error': str(e)}

    def _get_effective_platform(self) -> int:
        if self._main_controller is not None and hasattr(self._main_controller, 'get_effective_platform'):
            return self._main_controller.get_effective_platform()
        if self._main_controller is not None and hasattr(self._main_controller, 'get_platform'):
            return self._main_controller.get_platform()
        try:
            from core.pub.states.system import KEY_SYSTEM_EFFECTIVE_PLATFORM, KEY_SYSTEM_PLATFORM, PLATFORM_TEST
            return self.state_store.get(
                KEY_SYSTEM_EFFECTIVE_PLATFORM,
                self.state_store.get(KEY_SYSTEM_PLATFORM, PLATFORM_TEST),
            )
        except Exception:
            return 0

    def _get_current_source_mode(self) -> str:
        try:
            from core.pub.states.system import KEY_SYSTEM_SIMULATION_MODE
            if self.state_store.get(KEY_SYSTEM_SIMULATION_MODE, False):
                return 'sim'
        except Exception:
            pass
        return str(self.state_store.get('system.source_mode', 'real') or 'real')
    
    def _export_events(self):
        '''导出事件历史为JSON'''
        with self._event_history_lock:
            events_copy = list(self._event_history)
        
        export_data = {
            'exported_at': time.time(),
            'count': len(events_copy),
            'events': events_copy,
        }
        
        return JSONResponse(
            content=export_data,
            headers={
                'Content-Disposition': 'attachment; filename="events_export.json"',
                'Content-Type': 'application/json',
            }
        )
    
    def _export_state(self):
        '''导出全部状态为JSON'''
        states = {}
        if self.state_store:
            for key in self.state_store.keys():
                val = self.state_store.get(key)
                try:
                    json.dumps(val)
                    states[key] = val
                except (TypeError, ValueError):
                    states[key] = str(val)
        
        export_data = {
            'exported_at': time.time(),
            'count': len(states),
            'states': states,
        }
        
        return JSONResponse(
            content=export_data,
            headers={
                'Content-Disposition': 'attachment; filename="state_export.json"',
                'Content-Type': 'application/json',
            }
        )
    
    # ============ 生命周期 ============
    
    async def _close_all_websockets(self):
        '''关闭所有 WebSocket 连接'''
        with self._ws_clients_lock:
            clients = self._ws_clients.copy()
            self._ws_clients.clear()
        with self._fitness_ws_clients_lock:
            fitness_clients = self._fitness_ws_clients.copy()
            self._fitness_ws_clients.clear()
        for ws in clients:
            try:
                await ws.close(code=1001, reason="Server shutting down")
            except Exception as e:
                logger.debug(f"[Cleanup] 关闭 WebSocket 异常: {e}")
        for ws in fitness_clients:
            try:
                await ws.close(code=1001, reason="Server shutting down")
            except Exception as e:
                logger.debug(f"[Cleanup] 关闭 Fitness WebSocket 异常: {e}")
    
    def start(self):
        '''启动监控服务'''
        if not self._available:
            logger.warning("Monitor API not available, skipping start")
            return
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(
            target=self._run_server,
            name="MonitorAPI",
            daemon=True
        )
        self._thread.start()
        logger.info(f"Monitor API starting on http://{self.host}:{self.port}")
    
    def stop(self):
        '''停止监控服务'''
        if not self._available or not self._running:
            return
        
        self._running = False
        
        # 优雅关闭所有 WebSocket 连接
        if self._loop and self._loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(self._close_all_websockets(), self._loop)
                time.sleep(0.5)
            except Exception as e:
                logger.warning(f"Failed to close WebSocket connections: {e}")
        
        if self._server:
            self._server.should_exit = True
        if self._thread:
            self._thread.join(timeout=3.0)
        logger.info("Monitor API stopped")
    
    # ============ 音量控制 ============
    
    def _get_system_volume(self) -> dict:
        '''
        :brief 获取系统音量
        :return {"volume": int, "muted": bool, "supported": bool}
        '''
        if sys.platform != "linux":
            return {"volume": -1, "muted": False, "supported": False, "reason": "仅支持 Linux (ALSA)"}
        
        import subprocess
        try:
            result = subprocess.run(
                ["amixer", "get", "Master"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode != 0:
                return {"volume": -1, "muted": False, "supported": False, "reason": result.stderr.strip()}
            
            # 解析 amixer 输出: "Front Left: Playback 6554 [10%] [on]"
            volume = -1
            muted = False
            for line in result.stdout.splitlines():
                if "Playback" in line and "%" in line:
                    # 提取百分比
                    start = line.index("[") + 1
                    end = line.index("%")
                    volume = int(line[start:end])
                    muted = "[off]" in line
                    break
            
            return {"volume": volume, "muted": muted, "supported": True}
        except FileNotFoundError:
            return {"volume": -1, "muted": False, "supported": False, "reason": "amixer 未安装"}
        except Exception as e:
            return {"volume": -1, "muted": False, "supported": False, "reason": str(e)}
    
    def _set_system_volume(self, body: dict) -> dict:
        '''
        :brief 设置系统音量
        :param body: {"volume": 0-100} 或 {"mute": true/false}
        :return {"volume": int, "muted": bool}
        '''
        if sys.platform != "linux":
            return {"error": "仅支持 Linux (ALSA)"}
        
        import subprocess
        
        # 处理静音
        if "mute" in body:
            mute_val = "mute" if body["mute"] else "unmute"
            try:
                subprocess.run(
                    ["amixer", "set", "Master", mute_val],
                    capture_output=True, text=True, timeout=5
                )
            except Exception as e:
                return {"error": f"设置静音失败: {e}"}
            return self._get_system_volume()
        
        # 处理音量
        volume = body.get("volume")
        if volume is None:
            return {"error": "缺少 volume 参数"}
        
        try:
            volume = int(volume)
        except (TypeError, ValueError):
            return {"error": "volume 必须是整数"}
        
        if not (0 <= volume <= 100):
            return {"error": "volume 范围: 0-100"}
        
        try:
            result = subprocess.run(
                ["amixer", "set", "Master", f"{volume}%"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode != 0:
                return {"error": f"amixer 错误: {result.stderr.strip()}"}
            
            # 保存 ALSA 状态以持久化
            subprocess.run(["alsactl", "store"], capture_output=True, timeout=5)
        except FileNotFoundError:
            return {"error": "amixer 未安装"}
        except Exception as e:
            return {"error": f"设置音量失败: {e}"}
        
        return self._get_system_volume()
    
    # ============ 音频设备选择 ============
    
    def _get_audio_devices(self) -> dict:
        '''
        :brief 列出所有可用音频输入/输出设备及当前选中设备
        :return {"input_devices": [...], "output_devices": [...], "current_input": ..., "current_output": ...}
        '''
        mc = self._main_controller
        if not mc:
            return {"error": "MainController 不可用", "input_devices": [], "output_devices": []}
        
        try:
            from core.hal.hal_win.sound import AudioDeviceManager
        except ImportError:
            try:
                from core.hal.hal_linux.sound import AudioDeviceManager
            except ImportError:
                return {"error": "AudioDeviceManager 不可用", "input_devices": [], "output_devices": []}
        
        try:
            audio_mgr = AudioDeviceManager()
            try:
                input_devs = audio_mgr.list_input_devices()
                output_devs = audio_mgr.list_output_devices()
            finally:
                audio_mgr.terminate()
            
            current_input = None
            mic = getattr(mc, 'mic', None)
            if mic:
                current_input = {
                    "id": getattr(mic, '_device_id', None),
                    "sample_rate": getattr(mic, '_sample_rate', None),
                }
            
            current_output = None
            spk = getattr(mc, 'speaker', None)
            if spk:
                current_output = {
                    "id": getattr(spk, '_device_id', None),
                    "sample_rate": getattr(spk, '_sample_rate', None),
                    "requested_sample_rate": getattr(spk, '_requested_sample_rate', None),
                }
            
            hal_config = {}
            if mc.config_manager:
                try:
                    hal_config = mc.config_manager.load("hal").get("audio", {})
                except Exception:
                    pass
            
            return {
                "input_devices": [
                    {"id": d.id, "name": d.name, "channels": d.extra.get("channels", 1),
                     "rate": d.extra.get("rate", 44100), "host_api": d.extra.get("host_api", "")}
                    for d in input_devs
                ],
                "output_devices": [
                    {"id": d.id, "name": d.name, "channels": d.extra.get("channels", 1),
                     "rate": d.extra.get("rate", 44100), "host_api": d.extra.get("host_api", "")}
                    for d in output_devs
                ],
                "current_input": current_input,
                "current_output": current_output,
                "config": {
                    "input_device": hal_config.get("input_device", "default"),
                    "output_device": hal_config.get("output_device", "default"),
                    "sample_rate": hal_config.get("sample_rate", 44100),
                    "output_sample_rate": hal_config.get("output_sample_rate", None),
                },
            }
        except Exception as e:
            return {"error": str(e), "input_devices": [], "output_devices": []}
    
    def _set_audio_device(self, body: dict) -> dict:
        '''
        :brief 切换音频设备并保存到 hal.json
        :param body: {"type": "input"|"output", "device_id": int|str}
        :return {"status": "ok", ...} 或 {"error": ...}
        '''
        dev_type = body.get("type")
        device_id = body.get("device_id")
        
        if dev_type not in ("input", "output"):
            return {"error": "type 必须是 'input' 或 'output'"}
        if device_id is None:
            return {"error": "缺少 device_id 参数"}
        
        mc = self._main_controller
        if not mc:
            return {"error": "MainController 不可用"}
        
        # 更新 hal.json
        try:
            from config import CONFIG_PATH
            import json
            hal_path = os.path.join(CONFIG_PATH, "hal.json")
            with open(hal_path, 'r', encoding='utf-8') as f:
                hal_config = json.load(f)
            
            audio_section = hal_config.setdefault("audio", {})
            config_key = "input_device" if dev_type == "input" else "output_device"
            audio_section[config_key] = device_id
            
            with open(hal_path, 'w', encoding='utf-8') as f:
                json.dump(hal_config, f, ensure_ascii=False, indent=2)
            
            logger.info(f"[Audio] hal.json updated: {config_key}={device_id}")
        except Exception as e:
            return {"error": f"保存配置失败: {e}"}
        
        # 热切换设备
        try:
            self._hot_swap_audio_device(mc, dev_type, device_id)
        except Exception as e:
            logger.error(f"[Audio] 热切换失败: {e}")
            return {"status": "config_saved", "warning": f"配置已保存但热切换失败: {e}，重启后生效"}
        
        return {"status": "ok", "type": dev_type, "device_id": device_id}
    
    def _hot_swap_audio_device(self, mc, dev_type: str, device_id) -> None:
        '''
        :brief 运行时热切换音频设备
        '''
        try:
            from core.hal.hal_win.sound import AudioDeviceManager, AudioInput, AudioOutput
        except ImportError:
            from core.hal.hal_linux.sound import AudioDeviceManager, AudioInput, AudioOutput
        
        audio_mgr = AudioDeviceManager()
        try:
            devices = audio_mgr.list_input_devices() if dev_type == "input" else audio_mgr.list_output_devices()
        finally:
            audio_mgr.terminate()
        
        target = None
        for dev in devices:
            if dev.id == device_id or dev.name == device_id:
                target = dev
                break
        if not target:
            raise ValueError(f"设备 {device_id} 未找到")
        
        hal_config = {}
        if mc.config_manager:
            try:
                hal_config = mc.config_manager.load("hal").get("audio", {})
            except Exception:
                pass
        
        channels = hal_config.get("channels", 1)
        chunk_size = hal_config.get("chunk_size", 1024)
        
        if dev_type == "input":
            old_mic = getattr(mc, 'mic', None)
            if old_mic:
                try:
                    old_mic.close()
                except Exception:
                    pass
            rate = int(target.extra.get('rate', hal_config.get("sample_rate", 44100)))
            mc.mic = AudioInput(device_id=target.id, sample_rate=rate,
                                channels=channels, chunk_size=chunk_size)
            logger.info(f"[Audio] 麦克风已切换: {target.name} (id={target.id}, rate={rate})")
        else:
            old_spk = getattr(mc, 'speaker', None)
            if old_spk:
                try:
                    old_spk.close()
                except Exception:
                    pass
            output_rate = hal_config.get("output_sample_rate", None)
            rate = int(output_rate) if output_rate else int(target.extra.get('rate', 44100))
            mc.speaker = AudioOutput(device_id=target.id, sample_rate=rate,
                                     channels=channels, chunk_size=chunk_size)
            logger.info(f"[Audio] 扬声器已切换: {target.name} (id={target.id}, rate={rate})")
    
    def _broadcast_ws(self, message: dict):
        '''
        :brief 向所有 WebSocket 客户端广播消息
        :param message: JSON-serializable dict
        '''
        if not self._loop or not self._loop.is_running():
            return
        
        async def _send_all():
            with self._ws_clients_lock:
                clients = list(self._ws_clients)
            for ws in clients:
                try:
                    await ws.send_json(message)
                except Exception:
                    pass
        
        try:
            asyncio.run_coroutine_threadsafe(_send_all(), self._loop)
        except Exception:
            pass
    
    # ============ Teleop 配置 ============
    
    def _get_teleop_config(self) -> dict:
        '''获取 teleop 配置 + 实时状态'''
        result = {"supported": True, "config": {}, "status": {}}
        try:
            from config import CONFIG_PATH
            config_path = os.path.join(CONFIG_PATH, "teleop.json")
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    result["config"] = json.load(f)
            else:
                result["config"] = {}
                result["warning"] = "teleop.json not found"
        except Exception as e:
            result["config"] = {}
            result["warning"] = f"Failed to read config: {e}"

        result["config"].setdefault("button_mapping", {})
        
        # 实时状态
        try:
            ss = self.state_store
            platform_snapshot = self._get_platform_snapshot()
            result["status"] = {
                "active": ss.get("teleop.active", False),
                "mode": ss.get("teleop.mode", "none"),
                "speed_scale": ss.get("teleop.speed_scale", 0.5),
                "device": ss.get("teleop.device", ""),
                "last_command": ss.get("teleop.last_command", "--"),
                "effective_platform": platform_snapshot["effective_platform"],
            }
        except Exception:
            pass
        
        # 可用的轴名和按钮名（供前端下拉框用）
        result["available_axes"] = [
            {"code": "ABS_Y", "label": "左摇杆 Y (Left Stick Y)"},
            {"code": "ABS_X", "label": "左摇杆 X (Left Stick X)"},
            {"code": "ABS_RX", "label": "右摇杆 X (Right Stick X)"},
            {"code": "ABS_RY", "label": "右摇杆 Y (Right Stick Y)"},
            {"code": "ABS_Z", "label": "左扳机 (LT / L2)"},
            {"code": "ABS_RZ", "label": "右扳机 (RT / R2)"},
            {"code": "ABS_HAT0X", "label": "D-Pad X"},
            {"code": "ABS_HAT0Y", "label": "D-Pad Y"},
        ]
        result["available_buttons"] = [
            {"code": "BTN_SOUTH", "label": "A / ✕ (Cross)"},
            {"code": "BTN_EAST", "label": "B / ○ (Circle)"},
            {"code": "BTN_WEST", "label": "X / □ (Square)"},
            {"code": "BTN_NORTH", "label": "Y / △ (Triangle)"},
            {"code": "BTN_TL", "label": "LB / L1"},
            {"code": "BTN_TR", "label": "RB / R1"},
            {"code": "BTN_TL2", "label": "LT / L2 (Digital)"},
            {"code": "BTN_TR2", "label": "RT / R2 (Digital)"},
            {"code": "BTN_SELECT", "label": "Back / Select / Share"},
            {"code": "BTN_START", "label": "Start / Options"},
            {"code": "BTN_THUMBL", "label": "L3 (左摇杆按下)"},
            {"code": "BTN_THUMBR", "label": "R3 (右摇杆按下)"},
        ]
        result["available_actions"] = [
            {"id": "emergency_stop", "label": "紧急停止", "icon": "🛑", "desc": "立即停止所有运动"},
            {"id": "buzzer", "label": "蜂鸣器", "icon": "🔔", "desc": "短促蜂鸣"},
            {"id": "led_toggle", "label": "LED 开关", "icon": "💡", "desc": "切换 LED 灯"},
            {"id": "rgb_toggle", "label": "RGB 切换", "icon": "🌈", "desc": "循环 RGB 颜色"},
            {"id": "speed_down", "label": "速度 -", "icon": "⏬", "desc": "降低速度档位"},
            {"id": "speed_up", "label": "速度 +", "icon": "⏫", "desc": "提高速度档位"},
        ]
        # 预设方案
        result["presets"] = {
            "default": {
                "label": "默认 (FPS 双摇杆)",
                "desc": "左摇杆前后 + 右摇杆转向，主流 FPS/TPS 布局",
                "drive_mode": "stick",
                "button_mapping": {
                    "emergency_stop": "BTN_SOUTH",
                    "buzzer": "BTN_EAST",
                    "led_toggle": "BTN_WEST",
                    "rgb_toggle": "BTN_NORTH",
                    "speed_down": "BTN_TL",
                    "speed_up": "BTN_TR",
                },
            },
            "racing": {
                "label": "竞速 (扳机油门)",
                "desc": "RT 前进 + LT 后退 + 左摇杆转向，类似赛车游戏",
                "drive_mode": "trigger",
                "button_mapping": {
                    "emergency_stop": "BTN_SOUTH",
                    "buzzer": "BTN_EAST",
                    "led_toggle": "BTN_WEST",
                    "rgb_toggle": "BTN_NORTH",
                    "speed_down": "BTN_SELECT",
                    "speed_up": "BTN_START",
                },
            },
            "simple": {
                "label": "简易 (左摇杆全控)",
                "desc": "左摇杆同时控制前后和转向，适合新手",
                "drive_mode": "stick",
                "button_mapping": {
                    "emergency_stop": "BTN_SOUTH",
                    "buzzer": "BTN_EAST",
                    "led_toggle": "BTN_WEST",
                    "rgb_toggle": "BTN_NORTH",
                    "speed_down": "BTN_TL",
                    "speed_up": "BTN_TR",
                },
            },
        }
        return result
    
    def _set_teleop_config(self, body: dict) -> dict:
        '''更新 teleop 配置并热重载模块'''
        try:
            from config import CONFIG_PATH
            config_path = os.path.join(CONFIG_PATH, "teleop.json")
            
            # 读取现有配置
            current = {}
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    current = json.load(f)
            
            # 合并更新（只更新传入的字段）
            allowed_keys = {
                "enabled", "input_source", "drive_mode", "max_linear_speed", "max_angular_speed",
                "deadzone", "poll_rate", "speed_scale_step", "initial_speed_scale",
                "button_mapping",
            }
            updated_keys = []
            for key, value in body.items():
                if key in allowed_keys:
                    current[key] = value
                    updated_keys.append(key)
            
            if not updated_keys:
                return {"error": "No valid fields to update"}
            
            # 数值校验
            if "max_linear_speed" in current:
                current["max_linear_speed"] = max(0.05, min(2.0, float(current["max_linear_speed"])))
            if "max_angular_speed" in current:
                current["max_angular_speed"] = max(0.1, min(5.0, float(current["max_angular_speed"])))
            if "deadzone" in current:
                current["deadzone"] = max(0.0, min(0.5, float(current["deadzone"])))
            if "poll_rate" in current:
                current["poll_rate"] = max(5, min(100, int(current["poll_rate"])))
            if "initial_speed_scale" in current:
                current["initial_speed_scale"] = max(0.1, min(1.0, float(current["initial_speed_scale"])))
            if "speed_scale_step" in current:
                current["speed_scale_step"] = max(0.05, min(0.5, float(current["speed_scale_step"])))
            if "drive_mode" in current:
                if current["drive_mode"] not in ("trigger", "stick"):
                    current["drive_mode"] = "trigger"
            
            # 按钮映射校验
            for mapping_key in ("button_mapping",):
                if mapping_key in body:
                    bm = body[mapping_key]
                    if not isinstance(bm, dict):
                        return {"error": f"{mapping_key} must be a dict"}
                    btn_values = list(bm.values())
                    if len(btn_values) != len(set(btn_values)):
                        return {"error": f"Duplicate button bindings detected in {mapping_key}"}
            
            # 写入配置文件
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(current, f, ensure_ascii=False, indent=2)
            
            # 热重载 teleop 模块
            reload_result = "skipped"
            try:
                result = self._module_action("reload", "teleop")
                reload_result = result.get("status", "unknown")
            except Exception as e:
                reload_result = f"reload failed: {e}"
            
            return {
                "status": "ok",
                "updated_keys": updated_keys,
                "reload": reload_result,
                "config": current,
            }
        except Exception as e:
            return {"error": f"Failed to update teleop config: {e}"}
    
    # ============ 事件中文别名 ============
    
    # ============ 模块中文别名 ============
    
    _MODULE_ALIASES: Dict[str, str] = {
        "logger": "日志服务",
        "voice_recognition": "语音识别",
        "wakeup_word": "唤醒词检测",
        "text_to_speech": "语音合成",
        "controller": "底盘控制",
        "simulation_runtime": "仿真运行时",
        "object_tracking": "颜色追踪",
        "line_following": "巡线导航",
        "yolo_detector": "YOLO目标检测",
        "hand_gesture": "手势识别",
        "lidar_controller": "激光雷达",
        "slam": "SLAM建图",
        "navigation": "路径导航",
        "llm_service": "LLM服务",
        "llm_agent": "LLM智能体",
        "interaction_manager": "交互管理",
        "perception_fusion": "感知融合",
        "calibration": "校准工具",
        "teleop": "遥控操作",
        "person_follower": "人体跟随",
        "mqtt_client": "MQTT通信",
        "ws_streamer": "WebSocket流",
        "nano_tracker": "目标跟踪",
        "fall_detection": "跌倒检测",
        "qr_detector": "二维码识别",
    }
    
    _EVENT_ALIASES: Dict[str, str] = {
        # --- Core EventBus ---
        "RobotStartedEvent": "机器人已启动",
        "EmergencyStopEvent": "紧急停止",
        # --- 生命周期 ---
        "SystemLifecycleEvent": "系统生命周期",
        "SystemStartingEvent": "系统启动中",
        "SystemStartedEvent": "系统已启动",
        "SystemStoppingEvent": "系统停止中",
        "SystemStoppedEvent": "系统已停止",
        "SystemRestartingEvent": "系统重启中",
        "SystemRestartedEvent": "系统已重启",
        "SystemShutdownRequestEvent": "系统关闭请求",
        "SubmoduleLifecycleEvent": "子模块生命周期",
        "SubmoduleReloadRequestEvent": "子模块重载请求",
        "SubmoduleReloadingEvent": "子模块重载中",
        "SubmoduleReloadedEvent": "子模块已重载",
        "SubmoduleStartedEvent": "子模块已启动",
        "SubmoduleStoppedEvent": "子模块已停止",
        "SubmoduleErrorEvent": "子模块错误",
        # --- 错误 ---
        "BaseErrorEvent": "错误基础事件",
        "SubsystemErrorEvent": "子系统错误",
        "FatalSubsystemErrorEvent": "致命子系统错误",
        "ControllerErrorEvent": "主控错误",
        "ExternalErrorEvent": "外部依赖错误",
        # --- 硬件控制 ---
        "HardwareControlEvent": "硬件控制",
        "VideoStreamControlEvent": "视频流控制",
        "AudioInputStreamControlEvent": "音频输入流控制",
        "AudioOutputStreamControlEvent": "音频输出流控制",
        "LidarStreamControlEvent": "LiDAR流控制",
        "HardwareCalibrationStartEvent": "校准启动",
        "CalibrationProgressEvent": "校准进度",
        "CalibrationCompleteEvent": "校准完成",
        "CalibrationErrorEvent": "校准错误",
        "PlaySoundEvent": "播放音效",
        # --- AI/LLM ---
        "AgentRequestEvent": "AI代理请求",
        "AgentResponseEvent": "AI代理响应",
        "AgentActionEvent": "AI代理执行动作",
        "ActionResultEvent": "动作执行结果",
        # --- 行为 ---
        "FollowStartEvent": "开始人员跟随",
        "FollowStopEvent": "停止人员跟随",
        "FollowStatusEvent": "跟随状态更新",
        # --- 交互 ---
        "VoiceConfirmRequestEvent": "语音确认请求",
        "VoiceConfirmResponseEvent": "语音确认响应",
        "InteractionStateChangeEvent": "交互状态变化",
        # --- 导航 ---
        "LidarScanEvent": "LiDAR扫描数据",
        "ObstacleDetectedEvent": "障碍物检测",
        "ObstacleClearedEvent": "障碍物清除",
        "GoalPoseEvent": "导航目标位姿",
        "NavigationStatusEvent": "导航状态",
        "NavigationCancelEvent": "取消导航",
        "MapUpdateEvent": "地图更新",
        "WaypointReachedEvent": "到达航点",
        "PatrolStartEvent": "开始巡逻",
        "PatrolStopEvent": "停止巡逻",
        # --- 视觉 ---
        "TrackingStartEvent": "目标追踪启动",
        "TrackingResultEvent": "追踪结果",
        "TrackingLostEvent": "追踪丢失",
        "TrackingStopEvent": "追踪停止",
        "TrackingConfigUpdateEvent": "追踪配置更新",
        "DetectionResultEvent": "目标检测结果",
        "GestureDetectedEvent": "手势检测",
        "GestureStartEvent": "手势识别启动",
        "GestureStopEvent": "手势识别停止",
        "GestureActionEvent": "手势映射动作",
        "NanoTrackStartEvent": "NanoTrack追踪启动",
        "NanoTrackStopEvent": "NanoTrack追踪停止",
        # --- 工作流 ---
        "WorkflowEvent": "工作流事件",
        "WorkflowStartedEvent": "工作流已启动",
        "WorkflowStepEvent": "工作流步骤",
        "WorkflowCompletedEvent": "工作流已完成",
        "WorkflowErrorEvent": "工作流错误",
        "WorkflowAbortedEvent": "工作流已中止",
        "WorkflowExecuteRequestEvent": "请求执行工作流",
        "WorkflowAbortRequestEvent": "请求中止工作流",
        # --- 底盘/运动 ---
        "ChassisMoveEvent": "底盘移动",
        "ChassisStopEvent": "底盘停止",
        "ChassisBrakeEvent": "底盘制动",
        "ChassisStatusEvent": "底盘状态",
        "ChassisConfigEvent": "底盘配置",
        "ChassisEmergencyStopEvent": "底盘紧急停止",
        "ChassisRecoveryEvent": "底盘恢复",
        "ChassisTeleopEvent": "底盘遥控",
        "ChassisCommunicationEvent": "底盘通信状态",
        "ChassisErrorEvent": "底盘错误",
        "ChassisParameterValidationEvent": "底盘参数校验",
        "ChassisStateChangeEvent": "底盘状态变化",
        "ChassisPresetActionEvent": "底盘预制动作",
        "ChassisPresetActionCompleteEvent": "预制动作完成",
        "MotionEvent": "运动事件",
        "MotionCompleteEvent": "运动完成",
        "MotionErrorEvent": "运动错误",
        "OdometryUpdateEvent": "里程计更新",
        "OdometryResetEvent": "里程计重置",
        # --- 外设 ---
        "BuzzerEvent": "蜂鸣器控制",
        "LEDEvent": "LED控制",
        "RGBEvent": "RGB灯控制",
        "OLEDEvent": "OLED显示",
        "SensorRequestEvent": "传感器请求",
        "SensorDataEvent": "传感器数据",
        # --- 校准 ---
        "CalibrationStartEvent": "开始校准",
        "CalibrationStopEvent": "停止校准",
        "CalibrationResultEvent": "校准结果",
        "ServoAdjustEvent": "舵机调整",
        "ServoConfirmEvent": "舵机确认",
        "HardwareCalibrationStatusEvent": "硬件校准状态",
        # --- 跌倒检测 ---
        "FallDetectionStartEvent": "跌倒检测启动",
        "FallDetectionStopEvent": "跌倒检测停止",
        "FallDetectedEvent": "检测到跌倒",
        "FallRecoveredEvent": "跌倒已恢复",
        # --- 巡线 ---
        "LineFollowingStartEvent": "巡线启动",
        "LineFollowingStopEvent": "巡线停止",
        # --- LLM ---
        "LLMConversationClearEvent": "清除对话历史",
        "LLMServiceReadyEvent": "LLM服务就绪",
        "LLMProviderSwitchEvent": "切换LLM供应商",
        "LLMModelSwitchEvent": "切换LLM模型",
        # --- 日志 ---
        "LogLevelChangeEvent": "日志级别变更",
        # --- LiDAR ---
        "LidarModeChangeEvent": "LiDAR模式切换",
        "LidarStatusEvent": "LiDAR状态",
        # --- MQTT ---
        "MqttConnectedEvent": "MQTT已连接",
        "MqttDisconnectedEvent": "MQTT已断开",
        "RemoteCommandEvent": "远程控制指令",
        "RemoteConfigUpdateEvent": "远程配置更新",
        "TelemetryPublishEvent": "遥测数据发布",
        # --- 感知融合 ---
        "FusedObjectEvent": "融合感知对象",
        "FusedSceneEvent": "融合场景更新",
        "ObstacleLayerUpdatedEvent": "避障层更新",
        # --- QR ---
        "QRDetectionStartEvent": "QR码检测启动",
        "QRDetectionStopEvent": "QR码检测停止",
        "QRCodeDetectedEvent": "检测到QR码",
        # --- SLAM ---
        "SlamStartEvent": "SLAM建图启动",
        "SlamStopEvent": "SLAM建图停止",
        "SlamSaveMapEvent": "保存地图",
        "SlamLoadMapEvent": "加载地图",
        "SlamResetMapEvent": "重置地图",
        # --- 遥控 ---
        "TeleopEnableEvent": "启用/禁用遥控",
        "TeleopModeChangeEvent": "遥控模式切换",
        "TeleopSpeedScaleEvent": "速度缩放变更",
        # --- TTS ---
        "TTSRequestEvent": "TTS语音请求",
        "TTSStateChangeEvent": "TTS状态变化",
        "TTSSpeakStartEvent": "TTS开始说话",
        "TTSSpeakEndEvent": "TTS结束说话",
        "TTSEngineConfigEvent": "TTS引擎配置",
        # --- 语音识别 ---
        "MicrophoneStartedEvent": "麦克风开启",
        "MicrophoneStoppedEvent": "麦克风关闭",
        "VoiceRecognitionResultEvent": "语音识别结果",
        "VoiceRecognitionStopEvent": "语音识别停止",
        "VoiceRecognitionErrorEvent": "语音识别错误",
        "VoiceRecognitionControlEvent": "语音识别控制",
        "ModelLoadedEvent": "模型加载完成",
        "ModelLoadErrorEvent": "模型加载错误",
        "ASRInterruptedEvent": "语音识别被打断",
        "ASRTimeoutEvent": "语音识别超时",
        "ASRTextAvailableEvent": "语音文本可用",
        "ASRCompletedEvent": "语音识别完成",
        "ASRNoSpeechDetectedEvent": "未检测到语音",
        # --- 唤醒词 ---
        "WakeupDetectedEvent": "唤醒词检测成功",
        "WakeupStartEvent": "唤醒词检测启动",
        "WakeupStopEvent": "唤醒词检测停止",
        "WakeupStateChangeEvent": "唤醒词状态变更",
        "WakeupWordChangeEvent": "唤醒词修改",
        # --- WebSocket流 ---
        "StreamConnectedEvent": "WS流已连接",
        "StreamDisconnectedEvent": "WS流已断开",
        "MapReceivedEvent": "接收地图数据",
        # --- YOLO ---
        "YoloStartEvent": "YOLO检测启动",
        "YoloStopEvent": "YOLO检测停止",
        # --- 内部 ---
        "MainControllerShutdownEvent": "主控关闭",
        "MainControllerRestartEvent": "主控重启",
        "SubmoduleRestartRequestEvent": "子模块重启请求",
        "InternalStateSnapshotEvent": "内部状态快照",
        "InternalDiagnosticsEvent": "内部诊断",
        # --- 仿真 ---
        "SimulationModeEnterEvent": "进入仿真模式",
        "SimulationModeExitEvent": "退出仿真模式",
        "SimulationOdometryEvent": "仿真里程计更新",
        "SimulationLidarEvent": "仿真LiDAR数据",
        "CommandParsingStartEvent": "命令解析开始",
        "CommandParsingResultEvent": "命令解析结果",
        "CommandExecutionStepEvent": "命令执行步骤",
        "CommandExecutionDoneEvent": "命令执行完成",
    }
    
    def _get_event_aliases(self) -> dict:
        '''
        :brief 获取事件中文别名映射
        :return {"aliases": {event_type: chinese_name}, "count": int}
        '''
        return {
            "aliases": self._EVENT_ALIASES,
            "count": len(self._EVENT_ALIASES),
        }
    
    # ============ 仿真平台方法 ============
    
    def _enter_simulation(self, body: dict) -> dict:
        '''进入仿真模式'''
        ss = self.state_store
        try:
            from core.pub.event.simulation import SimulationModeEnterEvent
            from sub.controller.events import ChassisStopEvent
            from sub.teleop import TeleopEnableEvent
            platform_type = body.get("platform_type", "car")
            if platform_type == "dog":
                logger.warning("[Sim] dog 仿真平台已归档，自动回退到 car")
                platform_type = "car"
            if platform_type not in ("car", "test"):
                platform_type = "car"
            
            if ss.get("system.simulation_mode", False):
                return {"status": "already_active", "platform": ss.get("system.simulation_platform", "car")}

            self.event_bus.publish(ChassisStopEvent(source="MonitorAPI.simulation_takeover", emergency=False))
            self.event_bus.publish(TeleopEnableEvent(source="MonitorAPI.simulation_takeover", enabled=False))

            self.event_bus.publish(SimulationModeEnterEvent(
                source="MonitorAPI",
                platform_type=platform_type,
                reason="Web simulation entered",
            ))

            ss.set("system.simulation_mode", True)
            ss.set("system.simulation_platform", platform_type)
            ss.set("simulation.takeover.active", True)
            ss.set("teleop.real_car_reenable_required", True)
            self._sync_platform_state_snapshot(active=True, platform_type=platform_type)
            
            logger.info(f"[Sim] 进入仿真模式, 平台: {platform_type}")
            self._broadcast_ws({"type": "simulation_mode", "active": True, "platform": platform_type})
            return {"status": "ok", "platform": platform_type}
        except Exception as e:
            ss.set("system.simulation_mode", False)
            ss.set("system.simulation_platform", "")
            self._sync_platform_state_snapshot(active=False)
            return {"error": f"Failed to enter simulation: {e}"}
    
    def _exit_simulation(self) -> dict:
        '''退出仿真模式'''
        ss = self.state_store
        try:
            from core.pub.event.simulation import SimulationModeExitEvent
            
            if not ss.get("system.simulation_mode", False):
                return {"status": "not_active"}

            self.event_bus.publish(SimulationModeExitEvent(
                source="MonitorAPI",
                reason="Web simulation exited",
            ))

            ss.set("system.simulation_mode", False)
            ss.set("system.simulation_platform", "")
            ss.set("simulation.takeover.active", False)
            ss.set("teleop.real_car_reenable_required", True)
            ss.set("teleop.input_latch_cleared_at", time.time())
            self._sync_platform_state_snapshot(active=False)
            
            logger.info("[Sim] 退出仿真模式")
            self._broadcast_ws({"type": "simulation_mode", "active": False})
            return {"status": "ok"}
        except Exception as e:
            return {"error": f"Failed to exit simulation: {e}"}
    
    def _inject_sim_odometry(self, body: dict) -> dict:
        '''注入仿真里程计数据'''
        try:
            if not self.state_store.get("system.simulation_mode", False):
                return {"error": "Simulation mode not active"}

            runtime = self._get_simulation_runtime()
            if runtime and hasattr(runtime, "inject_odometry"):
                runtime.inject_odometry(
                    x=float(body.get("x", 0)),
                    y=float(body.get("y", 0)),
                    theta=float(body.get("theta", 0)),
                    linear_speed=float(body.get("linear_speed", 0)),
                    angular_speed=float(body.get("angular_speed", 0)),
                )
            else:
                from core.pub.event.simulation import SimulationOdometryEvent
                event = SimulationOdometryEvent(
                    source="simulation",
                    x=float(body.get("x", 0)),
                    y=float(body.get("y", 0)),
                    theta=float(body.get("theta", 0)),
                    linear_speed=float(body.get("linear_speed", 0)),
                    angular_speed=float(body.get("angular_speed", 0)),
                    timestamp=body.get("timestamp", time.time()),
                )
                self.event_bus.publish(event)
            return {"status": "ok"}
        except Exception as e:
            return {"error": f"Odometry injection failed: {e}"}
    
    def _inject_sim_lidar(self, body: dict) -> dict:
        '''注入仿真 LiDAR 数据'''
        try:
            if not self.state_store.get("system.simulation_mode", False):
                return {"error": "Simulation mode not active"}
            
            ranges = body.get("ranges", [])
            if not isinstance(ranges, list) or len(ranges) > 1000:
                return {"error": "ranges must be a list with <= 1000 elements"}

            runtime = self._get_simulation_runtime()
            if runtime and hasattr(runtime, "inject_lidar"):
                runtime.inject_lidar(
                    ranges=[float(r) for r in ranges],
                    angle_min=float(body.get("angle_min", 0)),
                    angle_increment=float(body.get("angle_increment", 0)),
                )
            else:
                from core.pub.event.simulation import SimulationLidarEvent
                event = SimulationLidarEvent(
                    source="simulation",
                    ranges=[float(r) for r in ranges],
                    angle_min=float(body.get("angle_min", 0)),
                    angle_max=float(body.get("angle_max", 6.283)),
                    angle_increment=float(body.get("angle_increment", 0)),
                    range_max=float(body.get("range_max", 5.0)),
                )
                self.event_bus.publish(event)
            return {"status": "ok"}
        except Exception as e:
            return {"error": f"Lidar injection failed: {e}"}
    
    def _inject_sim_command(self, body: dict) -> dict:
        '''注入文本命令到 LLM Agent'''
        try:
            from core.pub.event.simulation import CommandParsingStartEvent
            
            text = body.get("text", "").strip()
            if not text:
                return {"error": "text is required"}
            if len(text) > 500:
                return {"error": "text too long (max 500)"}
            
            # 发布命令解析开始事件
            self.event_bus.publish(CommandParsingStartEvent(
                source="simulation",
                raw_text=text,
            ))
            
            # 尝试通过 LLM Agent 处理
            try:
                from sub.llm_agent.events import AgentRequestEvent
                self.event_bus.publish(AgentRequestEvent(
                    source="simulation",
                    text=text,
                ))
                logger.info(f"[Sim] 命令注入: {text}")
                return {"status": "ok", "text": text, "routed_to": "llm_agent"}
            except ImportError:
                return {"status": "ok", "text": text, "routed_to": "none", "warning": "LLM Agent not available"}
        except Exception as e:
            return {"error": f"Command injection failed: {e}"}
    
    def _get_simulation_state(self) -> dict:
        '''获取仿真状态聚合数据'''
        ss = self.state_store
        runtime = self._get_simulation_runtime()
        runtime_state = runtime.get_state_snapshot() if runtime and hasattr(runtime, "get_state_snapshot") else {}
        platform_snapshot = self._get_platform_snapshot()
        
        result = {
            "active": ss.get("system.simulation_mode", False),
            "platform": ss.get("system.simulation_platform", ""),
            "physical_platform": platform_snapshot["physical_platform"],
            "effective_platform": platform_snapshot["effective_platform"],
            "pose": runtime_state.get("pose", {
                "x": ss.get("simulation.pose.x", 0.0),
                "y": ss.get("simulation.pose.y", 0.0),
                "theta": ss.get("simulation.pose.theta", 0.0),
            }),
            "velocity": runtime_state.get("velocity", {
                "linear": ss.get("simulation.linear_speed", 0.0),
                "angular": ss.get("simulation.angular_speed", 0.0),
                "steering_angle": ss.get("simulation.steering_angle", 0.0),
            }),
            "collided": runtime_state.get("collided", ss.get("simulation.collided", False)),
            "chassis": {
                "state": ss.get("chassis.state", "idle"),
                "linear_speed": ss.get("chassis.current_linear_speed", 0.0),
                "angular_speed": ss.get("chassis.target_angular_speed", 0.0),
                "target_linear": ss.get("chassis.target_linear_speed", 0.0),
                "target_angular": ss.get("chassis.target_angular_speed", 0.0),
            },
            "teleop": {
                "active": ss.get("teleop.active", False),
                "mode": ss.get("teleop.mode", "none"),
                "speed_scale": ss.get("teleop.speed_scale", 0.5),
                "device": ss.get("teleop.device", ""),
                "device_type": ss.get("teleop.device_type", "unknown"),
                "last_command": ss.get("teleop.last_command", "--"),
            },
            "voice": {
                "wakeup_active": ss.get("wakeup.listening", False),
                "asr_state": ss.get("voice_recognition.state", "idle"),
                "tts_state": ss.get("tts.state", "idle"),
            },
            "navigation": {
                "state": ss.get("navigation.state", "idle"),
                "has_goal": ss.get("navigation.has_goal", False),
            },
            "slam": {
                "state": ss.get("slam.state", "idle"),
                "map_id": ss.get("slam.map_id", ""),
            },
            "obstacles": runtime_state.get("obstacles", ss.get("simulation.scene.obstacles", [])),
            "peripherals": runtime_state.get("peripherals", ss.get("simulation.peripherals", {})),
        }
        return result

    def _get_simulation_scene(self) -> dict:
        runtime = self._get_simulation_runtime()
        if runtime and hasattr(runtime, "get_state_snapshot"):
            state = runtime.get_state_snapshot()
            return {
                "status": "ok",
                "platform": state.get("platform", ""),
                "obstacles": state.get("obstacles", []),
            }
        return {
            "status": "ok",
            "platform": self.state_store.get("system.simulation_platform", ""),
            "obstacles": self.state_store.get("simulation.scene.obstacles", []),
        }

    def _set_simulation_scene(self, body: dict) -> dict:
        obstacles = body.get("obstacles", [])
        if not isinstance(obstacles, list):
            return {"error": "obstacles must be a list"}
        runtime = self._get_simulation_runtime()
        if runtime and hasattr(runtime, "set_obstacles"):
            return runtime.set_obstacles(obstacles)
        return {"error": "Simulation runtime not available"}

    def _reset_simulation_scene(self, body: dict) -> dict:
        runtime = self._get_simulation_runtime()
        if runtime and hasattr(runtime, "reset_scene"):
            return runtime.reset_scene(bool(body.get("reset_obstacles", False)))
        return {"error": "Simulation runtime not available"}
    
    def _sim_navigate(self, body: dict) -> dict:
        '''设置仿真导航目标点'''
        try:
            if not self.state_store.get("system.simulation_mode", False):
                return {"error": "Simulation mode not active"}
            
            x = float(body.get("x", 0))
            y = float(body.get("y", 0))
            yaw = float(body.get("yaw", body.get("theta", 0)))
            
            try:
                from core.pub.event.navigation import GoalPoseEvent
                self.event_bus.publish(GoalPoseEvent(
                    source="simulation",
                    x=x, y=y, yaw=yaw,
                ))
                logger.info(f"[Sim] 导航目标: ({x:.2f}, {y:.2f}, {yaw:.2f})")
                return {"status": "ok", "goal": {"x": x, "y": y, "yaw": yaw}}
            except ImportError:
                return {"error": "Navigation module not available"}
        except Exception as e:
            return {"error": f"Navigate failed: {e}"}
    
    def _get_sim_map(self) -> dict:
        '''获取 SLAM 地图数据'''
        try:
            ss = self.state_store
            # 尝试从 SLAM 模块获取地图数据
            map_data = ss.get("slam.map_data", None)
            if map_data is not None:
                return {"status": "ok", "map": map_data}
            
            # 尝试从 DataBuffer 获取
            db = self.data_buffer
            if db.exists("slam_map"):
                payload = db.get("slam_map")
                metadata = db.get_metadata("slam_map")
                return {"status": "ok", "map": {"data": "available", "metadata": metadata}}
            
            return {"status": "ok", "map": None, "info": "No map data available"}
        except Exception as e:
            return {"error": f"Get map failed: {e}"}
    
    def _run_server(self):
        '''服务器线程'''
        try:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            config = uvicorn.Config(
                app=self.app,
                host=self.host,
                port=self.port,
                log_level="warning",
                access_log=False
            )
            self._server = uvicorn.Server(config)
            self._loop.run_until_complete(self._server.serve())
        except Exception as e:
            logger.error(f"Monitor API error: {e}")
        finally:
            if self._loop and not self._loop.is_closed():
                self._loop.close()
            self._loop = None


__all__ = ['MonitorAPI']
