"""
:brief WebSocket 流数据客户端子模块
:desc 高带宽数据（LiDAR 扫描、视频帧）传输到后端服务器。
      订阅 LiDAR 扫描事件 → 压缩(msgpack) → WebSocket 发送。
      接收后端处理结果（如处理后的地图更新）→ DataBuffer。
      支持自动重连、背压控制（队列满时丢弃最旧帧）。

:author
:date 2026/03/19
:version 1.0.3
:history
    1.0.3 - 2026/03/22
        :brief Debug模式自动切换到本地WebSocket
    1.0.2 - 2026/03/22
        :brief 连接容错: 最大重试10次, SSL错误立即停止, 成功后重置计数
    1.0.1 - 2026/03/21
        :brief 统一日志为 Logger.get_logger
    1.0.0 - 2026/03/19
        :brief 初始版本，LiDAR/视频流发送 + 地图接收
"""

from __future__ import annotations

import json
import queue
import threading
import time
from typing import Any, Dict, Optional

from core.init.submod import SubModule
from sub.logger import Logger
from .events import StreamConnectedEvent, StreamDisconnectedEvent, MapReceivedEvent
from .states import (
    KEY_WS_CONNECTED,
    KEY_WS_SERVER_URL,
    KEY_WS_FRAMES_SENT,
    KEY_WS_FRAMES_RECEIVED,
)

logger = Logger.get_logger("WsStreamer")

try:
    import websocket

    _HAS_WEBSOCKET = True
except ImportError:
    _HAS_WEBSOCKET = False
    logger.debug("[Deps] websocket-client 库不可用，WS 流客户端功能将禁用")

try:
    import msgpack

    _HAS_MSGPACK = True
except ImportError:
    _HAS_MSGPACK = False
    logger.debug("[Deps] msgpack 库不可用，将使用 JSON 序列化")


class WsStreamerModule(SubModule):
    """
    :brief WebSocket 流数据客户端子模块
    :desc 管理 WebSocket 连接，发送 LiDAR/视频流，接收后端处理结果
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "ws_streamer"

        self._ws: Optional[Any] = None
        self._server_url: str = ""
        self._device_id: str = ""
        self._max_fps: int = 10
        self._send_queue: queue.Queue = queue.Queue(maxsize=50)
        self._connected: bool = False
        self._frames_sent: int = 0
        self._frames_received: int = 0
        self._ws_thread: Optional[threading.Thread] = None
        self._send_thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._stream_types: list = []

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化 WebSocket 流客户端
        """
        if not _HAS_WEBSOCKET:
            self.handle_error(
                ImportError("websocket-client 库未安装"),
                fatal=True,
                error_code="E1015",
            )
            return

        try:
            config = self._load_config("ws_streamer", kwargs)

            self._server_url = config.get("server_url", "ws://localhost:8080/ws/stream")

            # Debug模式: 自动切换到本地 WebSocket
            _PROD_WS_HOSTS = ("fs.k1d.tech",)
            if self.is_debug():
                from urllib.parse import urlparse

                parsed = urlparse(self._server_url)
                if parsed.hostname in _PROD_WS_HOSTS:
                    self._server_url = "ws://localhost:8000/ws/stream"
                    logger.info("[WS] Debug模式: 自动切换到本地 ws://localhost:8000/ws/stream")

            self._device_id = config.get("device_id", "")
            self._max_fps = config.get("max_fps", 10)
            self._stream_types = config.get("stream_types", ["lidar"])

            # 设备 ID 默认从 MQTT 模块获取
            if not self._device_id:
                self._device_id = self.stateStore.get("mqtt_client.device_id", "robot-001")

            # 构建带设备 ID 的连接地址
            full_url = f"{self._server_url}/{self._device_id}"

            # 初始化状态
            self.stateStore.set(KEY_WS_CONNECTED, False)
            self.stateStore.set(KEY_WS_SERVER_URL, full_url)
            self.stateStore.set(KEY_WS_FRAMES_SENT, 0)
            self.stateStore.set(KEY_WS_FRAMES_RECEIVED, 0)

            # 订阅事件
            self.subscribe_events()

            # 启动 WebSocket 线程
            self._running = True
            self._ws_thread = threading.Thread(
                target=self._ws_connect_loop,
                name="ws-streamer-connect",
                daemon=True,
            )
            self._ws_thread.start()

            # 启动发送线程
            self._send_thread = threading.Thread(
                target=self._send_loop,
                name="ws-streamer-send",
                daemon=True,
            )
            self._send_thread.start()

            self._initialized = True
            logger.info(f"[WS] 初始化完成 url={full_url}")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E5002")

    def shutdown(self) -> None:
        """
        :brief 关闭 WebSocket 流客户端
        """
        self._running = False
        self.unsubscribe_events()

        if self._ws:
            try:
                self._ws.close()
            except Exception as e:
                logger.debug(f"[Cleanup] 关闭 WebSocket 异常: {e}")
            self._ws = None

        # 清空发送队列
        while not self._send_queue.empty():
            try:
                self._send_queue.get_nowait()
            except queue.Empty:
                break

        if self._ws_thread and self._ws_thread.is_alive():
            self._ws_thread.join(timeout=3.0)
        if self._send_thread and self._send_thread.is_alive():
            self._send_thread.join(timeout=3.0)

        self._connected = False
        self.stateStore.set(KEY_WS_CONNECTED, False)
        self._initialized = False
        logger.info("[WS] 已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        # 订阅 LiDAR 扫描事件（如果 stream_types 包含 lidar）
        if "lidar" in self._stream_types:
            try:
                from sub.lidar_controller.events import LidarScanEvent

                self.eventBus.subscribe(LidarScanEvent, self._on_lidar_scan)
            except ImportError:
                logger.debug("[WS] LidarScanEvent 不可用，跳过 LiDAR 流")

    def unsubscribe_events(self) -> None:
        try:
            from sub.lidar_controller.events import LidarScanEvent

            self.eventBus.unsubscribe(LidarScanEvent, self._on_lidar_scan)
        except ImportError:
            pass

    # ============ 数据源处理 ============

    def _on_lidar_scan(self, event) -> None:
        """
        :brief 处理 LiDAR 扫描事件，加入发送队列
        """
        if not self._connected:
            return

        data = {
            "type": "lidar_scan",
            "timestamp": event.timestamp,
            "angles": getattr(event, "angles", []),
            "distances": getattr(event, "distances", []),
        }

        self._enqueue_frame(data)

    def _enqueue_frame(self, data: Dict) -> None:
        """
        :brief 加入发送队列（背压控制：满则丢弃最旧帧）
        """
        try:
            self._send_queue.put_nowait(data)
        except queue.Full:
            # 丢弃最旧帧
            try:
                self._send_queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._send_queue.put_nowait(data)
            except queue.Full:
                pass

    # ============ WebSocket 连接管理 ============

    def _ws_connect_loop(self) -> None:
        """
        :brief WebSocket 连接循环（自动重连）
        :desc 超过 max_retries 次连续失败后停止重连，避免日志刷屏
        """
        full_url = f"{self._server_url}/{self._device_id}"
        reconnect_delay = 1.0
        max_retries = 10
        consecutive_failures = 0

        while self._running:
            try:
                self._ws = websocket.WebSocketApp(
                    full_url,
                    on_open=self._ws_on_open,
                    on_message=self._ws_on_message,
                    on_error=self._ws_on_error,
                    on_close=self._ws_on_close,
                )
                self._ws.run_forever(ping_interval=30, ping_timeout=10)
            except Exception as e:
                error_str = str(e).lower()
                if "ssl" in error_str or "certificate" in error_str:
                    logger.warning(f"[WS] SSL 连接失败: {e}，停止重连")
                    break
                logger.error(f"[WS] 连接异常: {e}")

            if self._running:
                if not self._connected:
                    consecutive_failures += 1
                else:
                    consecutive_failures = 0
                    reconnect_delay = 1.0

                if consecutive_failures >= max_retries:
                    logger.warning(f"[WS] 连续 {max_retries} 次连接失败，停止重连。可手动重启模块恢复。")
                    break

                logger.info(f"[WS] {reconnect_delay:.0f}s 后重连 ({consecutive_failures}/{max_retries})...")
                time.sleep(reconnect_delay)
                reconnect_delay = min(reconnect_delay * 2, 30.0)

    def _ws_on_open(self, ws) -> None:
        self._connected = True
        self.stateStore.set(KEY_WS_CONNECTED, True)
        logger.info("[WS] 连接已建立")

        self.eventBus.publish(
            StreamConnectedEvent(
                source=self.module_name,
                server_url=self._server_url,
            )
        )

    def _ws_on_message(self, ws, message) -> None:
        self._frames_received += 1
        self.stateStore.set(KEY_WS_FRAMES_RECEIVED, self._frames_received)

        try:
            if _HAS_MSGPACK and isinstance(message, bytes):
                data = msgpack.unpackb(message, raw=False)
            else:
                data = json.loads(message)

            msg_type = data.get("type", "")

            if msg_type == "map_update":
                self._handle_map_update(data)
            else:
                logger.debug(f"[WS] 收到消息 type={msg_type}")

        except Exception as e:
            logger.warning(f"[WS] 消息处理失败: {e}")

    def _ws_on_error(self, ws, error) -> None:
        error_str = str(error).lower()
        if "ssl" in error_str or "certificate" in error_str:
            logger.warning(f"[WS] SSL 错误: {error}")
        else:
            logger.warning(f"[WS] 连接错误: {error}")

    def _ws_on_close(self, ws, close_status_code, close_msg) -> None:
        self._connected = False
        self.stateStore.set(KEY_WS_CONNECTED, False)
        logger.info(f"[WS] 连接关闭 code={close_status_code}")

        self.eventBus.publish(
            StreamDisconnectedEvent(
                source=self.module_name,
                reason=str(close_msg or close_status_code),
            )
        )

    # ============ 发送循环 ============

    def _send_loop(self) -> None:
        """
        :brief 从队列取数据并发送
        """
        frame_interval = 1.0 / max(1, self._max_fps)

        while self._running:
            if not self._connected:
                time.sleep(0.5)
                continue

            try:
                data = self._send_queue.get(timeout=1.0)
            except queue.Empty:
                continue

            try:
                if _HAS_MSGPACK:
                    payload = msgpack.packb(data, use_bin_type=True)
                    self._ws.send(payload, opcode=websocket.ABNF.OPCODE_BINARY)
                else:
                    payload = json.dumps(data)
                    self._ws.send(payload)

                self._frames_sent += 1
                self.stateStore.set(KEY_WS_FRAMES_SENT, self._frames_sent)

            except Exception as e:
                logger.warning(f"[WS] 发送失败: {e}")

            time.sleep(frame_interval)

    # ============ 数据处理 ============

    def _handle_map_update(self, data: Dict) -> None:
        """
        :brief 处理后端发送的地图更新数据
        :param data: 地图数据字典
        """
        map_data_id = f"ws_streamer.map_{int(time.time())}"
        map_payload = data.get("map_data")

        if map_payload is not None:
            # 存入 DataBuffer
            if self.dataBuffer.exists(map_data_id):
                self.dataBuffer.release(map_data_id)
            self.dataBuffer.put(
                map_data_id,
                map_payload,
                metadata={
                    "source": self.module_name,
                    "resolution": data.get("resolution", 0.05),
                },
            )

            self.eventBus.publish(
                MapReceivedEvent(
                    source=self.module_name,
                    map_data_id=map_data_id,
                    resolution=data.get("resolution", 0.05),
                    width=data.get("width", 0),
                    height=data.get("height", 0),
                    origin_x=data.get("origin_x", 0.0),
                    origin_y=data.get("origin_y", 0.0),
                )
            )
