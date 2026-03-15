'''
:brief WebSocket 监控服务器 [已弃用]
:description 提供实时系统数据推送给监控工具。
    已被 MonitorAPI (FastAPI) 替代，保留作为回退方案。
    新功能请使用 MonitorAPI。

:author AC_FS32 Team
:date 2026/01/09
:version 1.0.0
:deprecated 请使用 core.MonitorAPI 替代
'''
import warnings
warnings.warn(
    "MonitorServer 已弃用，请使用 MonitorAPI (FastAPI) 替代。"
    "安装: pip install fastapi uvicorn",
    DeprecationWarning,
    stacklevel=2
)
import asyncio
import json
import logging
import threading
import time
from typing import TYPE_CHECKING, Set, Optional

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore
    from core.DataBuffer import DataBuffer
    from core.StreamChannel import StreamChannel

try:
    import websockets
    from websockets.server import WebSocketServerProtocol  # type: ignore
    _WEBSOCKETS_AVAILABLE = True
except ImportError:
    _WEBSOCKETS_AVAILABLE = False
    WebSocketServerProtocol = None  # type: ignore

logger = logging.getLogger("MonitorServer")


class MonitorServer:
    '''
    :brief WebSocket 监控服务器
    :desc 实时推送系统状态数据给监控客户端
    '''
    
    def __init__(
        self,
        event_bus: "EventBus",
        state_store: "StateStore",
        data_buffer: "DataBuffer",
        channels: dict,
        host: str = "127.0.0.1",
        port: int = 8765,
        update_interval: float = 0.5
    ):
        '''
        :param event_bus: 事件总线实例
        :param state_store: 状态存储实例
        :param data_buffer: 数据缓冲实例
        :param channels: 流通道字典
        :param host: 监听地址
        :param port: 监听端口
        :param update_interval: 数据推送间隔（秒）
        '''
        if not _WEBSOCKETS_AVAILABLE:
            raise ImportError("websockets library not installed. Run: pip install websockets")
        
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.channels = channels
        
        self.host = host
        self.port = port
        self.update_interval = update_interval
        
        # 连接的客户端
        if TYPE_CHECKING:
            self.clients: Set[WebSocketServerProtocol] = set()
        else:
            self.clients: Set = set()
        
        # 事件历史（最近100条）
        self.event_history = []
        self.max_history = 100
        
        # 控制标志
        self._running = False
        self._server = None
        self._loop = None
        self._thread = None
        
        # 订阅所有事件以记录历史
        from core.EventBus import Event
        self.event_bus.subscribe(Event, self._on_any_event)
    
    def _on_any_event(self, event):
        '''记录事件历史'''
        event_info = {
            'timestamp': time.time(),
            'type': type(event).__name__,
            'source': getattr(event, 'source', 'unknown'),
            'event_id': getattr(event, 'event_id', ''),
        }
        
        self.event_history.append(event_info)
        if len(self.event_history) > self.max_history:
            self.event_history.pop(0)
    
    def start(self):
        '''启动监控服务器'''
        if self._running:
            logger.warning("Monitor server already running")
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_server, name="MonitorServer", daemon=True)
        self._thread.start()
        logger.info(f"Monitor server starting on ws://{self.host}:{self.port}")
    
    def stop(self):
        '''停止监控服务器'''
        if not self._running:
            return
        
        self._running = False
        
        # 关闭所有客户端连接
        if self._loop and self._server:
            asyncio.run_coroutine_threadsafe(self._shutdown(), self._loop)
        
        if self._thread:
            self._thread.join(timeout=2.0)
        
        logger.info("Monitor server stopped")
    
    async def _shutdown(self):
        '''异步关闭服务器'''
        if self._server:
            self._server.close()
            await self._server.wait_closed()
    
    def _run_server(self):
        '''运行服务器的线程函数'''
        try:
            # 创建新的事件循环
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            
            # 定义异步启动函数
            async def start():
                if not _WEBSOCKETS_AVAILABLE:
                    raise RuntimeError("websockets library not available")
                self._server = await websockets.serve(  # type: ignore
                    self._handle_client,
                    self.host,
                    self.port
                )
                logger.info(f"Monitor server running on ws://{self.host}:{self.port}")
            
            # 启动服务器
            self._loop.run_until_complete(start())
            
            # 运行事件循环
            self._loop.run_forever()
            
        except Exception as e:
            logger.exception(f"Monitor server error: {e}")
        finally:
            if self._loop:
                self._loop.close()
    
    async def _handle_client(self, websocket):
        '''处理客户端连接'''
        client_id = f"{websocket.remote_address[0]}:{websocket.remote_address[1]}"
        logger.info(f"Monitor client connected: {client_id}")
        
        self.clients.add(websocket)
        
        try:
            # 发送欢迎消息
            await websocket.send(json.dumps({
                'type': 'welcome',
                'message': 'Connected to AC_FS32 Monitor Server',
                'timestamp': time.time()
            }))
            
            # 启动数据推送任务
            push_task = asyncio.create_task(self._push_data(websocket))
            
            # 接收客户端消息（用于未来的交互）
            async for message in websocket:
                # 可以处理客户端请求
                pass
            
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"Monitor client disconnected: {client_id}")
        except Exception as e:
            logger.error(f"Error handling client {client_id}: {e}")
        finally:
            self.clients.discard(websocket)
            if 'push_task' in locals():
                push_task.cancel()
    
    async def _push_data(self, websocket):
        '''定期推送系统数据'''
        while self._running:
            try:
                data = self._collect_system_data()
                await websocket.send(json.dumps(data))
                await asyncio.sleep(self.update_interval)
            except Exception as e:
                logger.debug(f"Push data error: {e}")
                break
    
    def _collect_system_data(self) -> dict:
        '''收集系统数据'''
        return {
            'type': 'system_data',
            'timestamp': time.time(),
            'event_subscribers': self._get_event_subscribers(),
            'states': self._get_states(),
            'databuffer': self._get_databuffer_status(),
            'streams': self._get_stream_stats(),
            'event_history': self.event_history[-20:],  # 最近20条
        }
    
    def _get_event_subscribers(self) -> dict:
        '''获取事件订阅关系'''
        result = {}
        for event_type, handlers in self.event_bus._subscribers.items():
            result[event_type.__name__] = [
                h.__name__ for h in handlers
            ]
        return result
    
    def _get_states(self) -> dict:
        '''获取所有状态'''
        states = {}
        for key in self.state_store.keys():
            value = self.state_store.get(key)
            # 转换为可序列化的格式
            try:
                json.dumps(value)
                states[key] = value
            except:
                states[key] = str(value)
        return states
    
    def _get_databuffer_status(self) -> dict:
        '''获取数据缓冲状态'''
        ids = self.data_buffer.list_ids()
        items = []
        
        for data_id in ids[:50]:  # 最多返回50个
            try:
                meta = self.data_buffer.get_metadata(data_id)
                is_available = self.data_buffer.exists(data_id)
                
                items.append({
                    'id': data_id,
                    'metadata': meta,  # 包含完整的元数据
                    'timestamp': meta.get('timestamp', 0),
                    'status': 'available' if is_available else 'released'
                })
            except Exception as e:
                # 如果获取失败，至少返回ID
                items.append({
                    'id': data_id,
                    'metadata': {'error': str(e)},
                    'timestamp': 0,
                    'status': 'error'
                })
        
        return {
            'total_count': len(ids),
            'items': items
        }
    
    def _get_stream_stats(self) -> dict:
        '''获取流通道统计'''
        stats = {}
        for name, channel in self.channels.items():
            stats[name] = {
                'name': name,
                'subscribers': len(channel._subscribers),
                'queue_size': channel._queue.qsize(),
                'max_size': channel._maxsize,
                'running': channel._running
            }
        return stats


__all__ = ['MonitorServer']
