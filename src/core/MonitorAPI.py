'''
:brief FastAPI 监控服务
:desc 
    提供 REST API + WebSocket 双向通信的监控服务。
    替代旧的 MonitorServer（纯 WebSocket 推送），新增：
    - REST 端点查询系统状态
    - WebSocket 双向通信（Push + 客户端命令）
    - 静态文件服务（web/ 前端）
    - 事件发布接口

:author AI
:date 2026/02/05
:version 1.0.0
:history
    1.0.0 - 2026/02/05
        :brief 初始版本，替代 MonitorServer
'''
from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Set, Optional, Any, Dict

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
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect
    from fastapi.staticfiles import StaticFiles
    from fastapi.responses import FileResponse, JSONResponse
    import uvicorn
    _FASTAPI_AVAILABLE = True
except ImportError:
    _FASTAPI_AVAILABLE = False
    # 为类型检查器提供占位
    if TYPE_CHECKING:
        from fastapi import FastAPI, WebSocket, WebSocketDisconnect
        from fastapi.staticfiles import StaticFiles
        from fastapi.responses import FileResponse, JSONResponse
        import uvicorn

logger = logging.getLogger("MonitorAPI")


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
        update_interval: float = 0.5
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
        
        self.host = host
        self.port = port
        self.update_interval = update_interval
        
        # WebSocket 连接（多线程访问，需加锁）
        self._ws_clients: Set[WebSocket] = set()
        self._ws_clients_lock = threading.Lock()
        
        # Fitness WebSocket 连接
        self._fitness_ws_clients: Set[WebSocket] = set()
        self._fitness_ws_clients_lock = threading.Lock()
        
        # 事件历史（EventBus 线程写入，API 线程读取，需加锁）
        self._event_history: list = []
        self._event_history_lock = threading.Lock()
        self._max_history = 200
        
        # 控制标志
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._server: Optional[Any] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._start_time = time.time()
        
        # 订阅所有事件
        from core.EventBus import Event
        self.event_bus.subscribe(Event, self._on_any_event)
        
        # 创建 FastAPI 应用
        self.app = self._create_app()
    
    def _create_app(self) -> "FastAPI":
        '''创建 FastAPI 应用'''
        app = FastAPI(title="AC_FS32 Monitor", docs_url=None, redoc_url=None)
        
        # --- REST 端点 ---
        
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
        
        @app.post("/api/event")
        async def publish_event(body: dict):
            '''
            发布事件。body 格式: {"event_type": "ChassisMoveEvent", "params": {"linear_speed": 0.3}}
            '''
            return self._handle_publish_event(body)
        
        @app.post("/api/module/{action}/{module_name}")
        async def module_action(action: str, module_name: str):
            '''子模块控制: start/stop/reload'''
            return self._handle_module_action(action, module_name)
        
        # --- WebSocket 端点 ---
        
        @app.websocket("/ws")
        async def websocket_endpoint(ws: WebSocket):
            await ws.accept()
            with self._ws_clients_lock:
                self._ws_clients.add(ws)
            client_info = f"{ws.client.host}:{ws.client.port}" if ws.client else "unknown"
            logger.info(f"WebSocket 客户端连接: {client_info}")
            
            try:
                # 发送欢迎消息
                await ws.send_json({
                    "type": "welcome",
                    "message": "Connected to AC_FS32 Monitor",
                    "timestamp": time.time()
                })
                
                # 启动推送任务
                push_task = asyncio.create_task(self._push_loop(ws))
                
                try:
                    # 接收客户端消息
                    while True:
                        data = await ws.receive_text()
                        await self._handle_ws_message(ws, data)
                finally:
                    push_task.cancel()
                    
            except WebSocketDisconnect:
                logger.info(f"WebSocket 客户端断开: {client_info}")
            except Exception as e:
                logger.debug(f"WebSocket 错误: {e}")
            finally:
                with self._ws_clients_lock:
                    self._ws_clients.discard(ws)
        
        @app.websocket("/ws/fitness")
        async def websocket_fitness(ws: WebSocket):
            await ws.accept()
            with self._fitness_ws_clients_lock:
                self._fitness_ws_clients.add(ws)
            client_info = f"{ws.client.host}:{ws.client.port}" if ws.client else "unknown"
            logger.info(f"Fitness WebSocket 客户端连接: {client_info}")
            
            try:
                await ws.send_json({
                    "type": "welcome",
                    "channel": "fitness",
                    "timestamp": time.time()
                })
                
                while True:
                    data = await ws.receive_text()
                    # Client can send commands (e.g., start/stop exercise)
                    await self._handle_fitness_ws_message(ws, data)
            except WebSocketDisconnect:
                logger.info(f"Fitness WebSocket 客户端断开: {client_info}")
            except Exception as e:
                logger.debug(f"Fitness WebSocket 错误: {e}")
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
    
    async def _handle_ws_message(self, websocket: WebSocket, raw: str):
        '''处理客户端 WebSocket 消息'''
        try:
            msg = json.loads(raw)
            cmd = msg.get("command")
            
            if cmd == "publish_event":
                try:
                    result = self._handle_publish_event(msg)
                    await websocket.send_json(result)
                except Exception as e:
                    logger.error(f"[Monitor] Error publishing event: {e}")
                    await websocket.send_json({"error": str(e)})
            elif cmd == "module_action":
                try:
                    result = self._handle_module_action(
                        msg.get("action", ""),
                        msg.get("module_name", "")
                    )
                    await websocket.send_json(result)
                except Exception as e:
                    logger.error(f"[Monitor] Error handling action: {e}")
                    await websocket.send_json({"error": str(e)})
        except json.JSONDecodeError:
            logger.debug(f"无效的 WebSocket 消息: {raw[:100]}")
        except Exception as e:
            logger.error(f"[Monitor] Error handling WebSocket message: {e}")
    
    async def _handle_fitness_ws_message(self, websocket: WebSocket, raw: str):
        '''处理 Fitness WebSocket 客户端消息'''
        try:
            msg = json.loads(raw)
            cmd = msg.get("command")
            if cmd == "start_exercise":
                result = self._handle_publish_event({
                    "event_type": "SitupStartEvent",
                    "params": {"duration_sec": msg.get("duration", 60)}
                })
                await websocket.send_json(result)
            elif cmd == "stop_exercise":
                result = self._handle_publish_event({
                    "event_type": "SitupStopEvent",
                    "params": {}
                })
                await websocket.send_json(result)
        except json.JSONDecodeError:
            logger.debug(f"无效的 Fitness WS 消息: {raw[:100]}")
        except Exception as e:
            logger.error(f"[Monitor] Fitness WS 消息处理错误: {e}")
    
    # ============ 事件记录 ============
    
    def _on_any_event(self, event):
        '''记录事件到历史'''
        event_info = {
            'timestamp': time.time(),
            'type': type(event).__name__,
            'source': getattr(event, 'source', 'unknown'),
            'event_id': str(getattr(event, 'event_id', '')),
        }
        
        # 捕获事件的可序列化字段
        for k, v in vars(event).items():
            if k.startswith('_') or k in ('source', 'event_id', 'timestamp'):
                continue
            try:
                json.dumps(v)
                event_info[k] = v
            except (TypeError, ValueError):
                event_info[k] = str(v)
        
        with self._event_history_lock:
            self._event_history.append(event_info)
            if len(self._event_history) > self._max_history:
                excess = len(self._event_history) - self._max_history
                del self._event_history[:excess]
        
        # Broadcast fitness events to dedicated clients
        if type(event).__name__ in ('SitupCountUpdateEvent', 'SitupSessionEndEvent', 'SitupStartEvent', 'SitupStopEvent'):
            self._broadcast_fitness_event(event_info)
    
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
        '''获取子模块信息'''
        # 从 StateStore 中收集模块状态
        modules = {}
        for key in self.state_store.keys():
            parts = key.split('.')
            if len(parts) >= 2:
                mod = parts[0]
                if mod not in ('system', 'hal'):
                    modules.setdefault(mod, {})
        return {"modules": modules}
    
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
        '''子模块控制'''
        if action not in ("start", "stop", "reload"):
            return {"error": f"Unknown action: {action}"}
        
        if action == "reload":
            from core.pub.event.lifecycle import SubmoduleReloadRequestEvent
            self.event_bus.publish(SubmoduleReloadRequestEvent(module_name=module_name))
            return {"status": "ok", "action": "reload", "module": module_name}
        
        return {
            "status": "error",
            "message": f"Module start/stop not supported via API. Use EventBus lifecycle events or 'reload' action."
        }
    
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
