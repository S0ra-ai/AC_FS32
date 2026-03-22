'''
:brief MQTT 桥接客户端
:desc 后端与机器人终端之间的 MQTT 通信桥梁。
     订阅设备遥测、状态和事件主题，提供指令下发接口。
     基于 paho-mqtt v2 CallbackAPIVersion.VERSION2，后台线程运行。

:author AC_FS32
:date 2026/03/19
:version 1.1.0
:history
    1.1.0 - 2026/03/22
        :brief 添加 TLS 支持 + 连续失败慢速重试(60s) + 日志降频
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any, Callable, Dict, Optional

from backend.config import settings

logger = logging.getLogger(__name__)

try:
    import paho.mqtt.client as mqtt
    from paho.mqtt.enums import CallbackAPIVersion
    _HAS_MQTT = True
except ImportError:
    _HAS_MQTT = False
    logger.warning("[MQTT] paho-mqtt 不可用，桥接功能将禁用")


# Topic 后缀到处理函数的路由表类型
_HandlerFunc = Callable[[str, dict], None]


class MqttBridge:
    '''
    :brief MQTT 桥接客户端
    :desc 后台线程运行，自动重连，将收到的消息按 topic 后缀路由到对应处理器。
    '''

    # 订阅的 topic 模板（+ 为设备通配符）
    _SUBSCRIBE_PATTERNS: list[tuple[str, int]] = [
        ("ac_fs32/+/telemetry", 0),
        ("ac_fs32/+/status", 1),
        ("ac_fs32/+/events", 1),
        ("ac_fs32/+/fitness", 1),
    ]

    # 连续快速失败上限，超过后切换为慢速重试
    _MAX_FAST_FAILURES: int = 5
    # 慢速重试间隔（秒）
    _SLOW_RETRY_INTERVAL: float = 60.0

    def __init__(self) -> None:
        self._client: Optional[Any] = None
        self._broker: str = settings.MQTT_BROKER
        self._port: int = settings.MQTT_PORT
        self._use_tls: bool = settings.MQTT_USE_TLS
        self._username: str = settings.MQTT_USERNAME
        self._password: str = settings.MQTT_PASSWORD
        self._connected: bool = False
        self._running: bool = False
        self._lock = threading.Lock()
        self._consecutive_failures: int = 0
        self._retry_timer: Optional[threading.Timer] = None

        # topic 后缀 → 处理函数
        self._handlers: Dict[str, _HandlerFunc] = {}

    # ── 生命周期 ──────────────────────────────────────────────

    def start(self) -> None:
        '''
        :brief 启动 MQTT 桥接（连接 broker 并进入后台循环）
        '''
        if not _HAS_MQTT:
            logger.warning("[MQTT] paho-mqtt 未安装，跳过启动")
            return

        with self._lock:
            if self._running:
                logger.warning("[MQTT] 桥接已在运行")
                return

            self._client = mqtt.Client(
                callback_api_version=CallbackAPIVersion.VERSION2,
                client_id="ac_fs32_backend",
                clean_session=True,
            )

            self._client.on_connect = self._on_connect
            self._client.on_disconnect = self._on_disconnect
            self._client.on_message = self._on_message

            if self._username:
                self._client.username_pw_set(self._username, self._password)

            # TLS: port 8883 需要 tls_set()
            if self._use_tls:
                import ssl
                self._client.tls_set(cert_reqs=ssl.CERT_NONE)
                self._client.tls_insecure_set(True)

            # 自动重连间隔：1s ~ 120s
            self._client.reconnect_delay_set(min_delay=1, max_delay=120)

            self._running = True
            self._consecutive_failures = 0

        try:
            self._client.connect_async(self._broker, self._port, keepalive=60)
            self._client.loop_start()
            logger.info(
                "[MQTT] 桥接已启动 broker=%s:%d", self._broker, self._port
            )
        except Exception as e:
            logger.error("[MQTT] 连接失败（将自动重连）: %s", e)

    def stop(self) -> None:
        '''
        :brief 停止 MQTT 桥接并释放资源
        '''
        with self._lock:
            self._running = False
            if self._retry_timer is not None:
                self._retry_timer.cancel()
                self._retry_timer = None

        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None

        self._connected = False
        logger.info("[MQTT] 桥接已停止")

    # ── 发布 / 订阅 ──────────────────────────────────────────

    def publish(self, topic: str, payload: dict, qos: int = 1) -> bool:
        '''
        :brief 向指定 topic 发布 JSON 消息
        :param topic: MQTT 主题
        :param payload: 消息负载（将序列化为 JSON）
        :param qos: 服务质量等级
        :return 发布是否成功
        '''
        if self._client is None or not self._connected:
            logger.warning("[MQTT] 未连接，无法发布: %s", topic)
            return False

        try:
            msg = json.dumps(payload, ensure_ascii=False)
            info = self._client.publish(topic, msg, qos=qos)
            info.wait_for_publish(timeout=5.0)
            return True
        except Exception as e:
            logger.error("[MQTT] 发布失败 topic=%s: %s", topic, e)
            return False

    def register_handler(self, suffix: str, handler: _HandlerFunc) -> None:
        '''
        :brief 注册 topic 后缀处理器
        :param suffix: topic 最后一段（如 "telemetry"）
        :param handler: 处理函数 handler(device_id, payload)
        '''
        self._handlers[suffix] = handler

    @property
    def is_connected(self) -> bool:
        '''当前是否已连接 broker'''
        return self._connected

    # ── 回调 ──────────────────────────────────────────────────

    def _on_connect(
        self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any = None
    ) -> None:
        '''
        :brief 连接成功回调：订阅预定义 topic
        '''
        if reason_code == 0:
            self._connected = True
            self._consecutive_failures = 0
            logger.info("[MQTT] 已连接 broker")

            for pattern, qos in self._SUBSCRIBE_PATTERNS:
                client.subscribe(pattern, qos=qos)
                logger.info("[MQTT] 已订阅: %s (QoS %d)", pattern, qos)
        else:
            logger.error("[MQTT] 连接被拒 reason_code=%s", reason_code)

    def _on_disconnect(
        self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any = None
    ) -> None:
        '''
        :brief 断开回调：快速失败超限后切换为每分钟慢速重试
        '''
        self._connected = False
        if self._running:
            self._consecutive_failures += 1
            if self._consecutive_failures <= 3:
                logger.warning(
                    "[MQTT] 连接断开 (reason=%s, %d/%d)，将自动重连",
                    reason_code, self._consecutive_failures, self._MAX_FAST_FAILURES
                )
            elif self._consecutive_failures == self._MAX_FAST_FAILURES:
                logger.warning(
                    "[MQTT] 连续 %d 次快速重连失败，切换为每 %ds 慢速重试",
                    self._consecutive_failures, int(self._SLOW_RETRY_INTERVAL)
                )
                try:
                    client.loop_stop()
                except Exception:
                    pass
                self._schedule_slow_retry()
        else:
            logger.info("[MQTT] 已主动断开")

    def _schedule_slow_retry(self) -> None:
        '''
        :brief 安排一次慢速重试：60s 后重新连接
        '''
        if not self._running or self._client is None:
            return
        self._retry_timer = threading.Timer(self._SLOW_RETRY_INTERVAL, self._slow_retry)
        self._retry_timer.daemon = True
        self._retry_timer.start()

    def _slow_retry(self) -> None:
        '''
        :brief 慢速重试回调：重新启动 paho loop 并尝试连接
        '''
        if not self._running or self._client is None:
            return
        self._consecutive_failures = 0
        logger.info("[MQTT] 慢速重试：尝试重新连接 %s:%d", self._broker, self._port)
        try:
            self._client.loop_start()
        except Exception as e:
            logger.debug("[MQTT] 慢速重试失败: %s", e)

    def _on_message(self, client: Any, userdata: Any, msg: Any) -> None:
        '''
        :brief 消息路由：按 topic 后缀分发到注册的处理器
        '''
        try:
            parts = msg.topic.split("/")
            # 期望格式: ac_fs32/{device_id}/{suffix}
            if len(parts) < 3:
                logger.debug("[MQTT] 忽略格式不符的 topic: %s", msg.topic)
                return

            device_id = parts[1]
            suffix = parts[2]
            payload = json.loads(msg.payload.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, IndexError) as e:
            logger.warning("[MQTT] 消息解析失败 topic=%s: %s", msg.topic, e)
            return

        handler = self._handlers.get(suffix)
        if handler is not None:
            try:
                handler(device_id, payload)
            except Exception as e:
                logger.error("[MQTT] 处理器异常 suffix=%s: %s", suffix, e)
        else:
            logger.debug("[MQTT] 无处理器 suffix=%s", suffix)


def _create_bridge() -> MqttBridge:
    '''
    :brief 创建桥接单例并注册默认处理器
    :return 配置完成的 MqttBridge 实例
    '''
    from backend.mqtt_bridge.handlers.telemetry import handle_telemetry
    from backend.mqtt_bridge.handlers.events import handle_event
    from backend.mqtt_bridge.handlers.fitness import handle_fitness

    bridge = MqttBridge()
    bridge.register_handler("telemetry", handle_telemetry)
    bridge.register_handler("events", handle_event)
    # status 消息也走 telemetry handler 更新心跳
    bridge.register_handler("status", handle_telemetry)
    bridge.register_handler("fitness", handle_fitness)
    return bridge


# 模块级单例，由 main.py lifespan 调用 start()/stop()
mqtt_bridge: MqttBridge = _create_bridge()
