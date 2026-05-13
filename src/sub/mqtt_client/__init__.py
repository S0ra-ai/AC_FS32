"""
:brief MQTT 客户端子模块
:desc 通过 MQTT 协议实现机器人与服务器的双向通信。
      发布：设备状态、传感器遥测、系统事件
      订阅：远程控制指令、配置更新
      收到的 MQTT 消息转化为 EventBus 事件分发。

      Topic 设计：
      - ac_fs32/{device_id}/telemetry    → 遥测（电池/IMU/CPU/RAM）[QoS 0]
      - ac_fs32/{device_id}/status       → 设备状态（在线/离线）[QoS 1, retain]
      - ac_fs32/{device_id}/events       → 系统事件（唤醒/指令/错误）[QoS 1]
      - ac_fs32/{device_id}/control      ← 远程控制指令 [QoS 1]
      - ac_fs32/{device_id}/config       ← 配置更新推送 [QoS 1]

:author
:date 2026/03/19
:version 1.1.1
:history
    1.1.1 - 2026/03/22
        :brief 修复 self.logger AttributeError (使用模块级 logger)
    1.1.0 - 2026/03/22
        :brief Debug模式MQTT自动切换到本地broker
    1.0.3 - 2026/03/22
        :brief 连接容错改为慢速重试: 5次快速失败后每60s重试一次
    1.0.2 - 2026/03/22
        :brief 连接容错: 连续10次失败停止重连, 成功后重置计数
    1.0.1 - 2026/03/21
        :brief 统一日志为 Logger.get_logger
    1.0.0 - 2026/03/19
        :brief 初始版本，连接管理/遥测发布/远程控制
"""

from __future__ import annotations

import json
import platform
import threading
import time
import uuid
from typing import Any, Dict, Optional

from core.init.submod import SubModule
from core.pub.event.runtime import RuntimeActionResultEvent
from core.pub.event.remote_rescue import RemoteRescueCommandEvent, RemoteRescueResultEvent
from core.pub.event.semantic import PlanAcceptedEvent, PlanCandidateEvent
from sub.logger import Logger
from core.pub.event.errors import BaseErrorEvent
from .events import (
    MqttConnectedEvent,
    MqttDisconnectedEvent,
    RemoteCommandEvent,
    RemoteConfigUpdateEvent,
    TelemetryPublishEvent,
)
from .states import (
    KEY_MQTT_CONNECTED,
    KEY_MQTT_BROKER_URL,
    KEY_MQTT_DEVICE_ID,
    KEY_MQTT_LAST_HEARTBEAT,
    KEY_MQTT_MSG_SENT,
    KEY_MQTT_MSG_RECEIVED,
)

logger = Logger.get_logger("MqttClient")

try:
    import paho.mqtt.client as mqtt

    _HAS_MQTT = True
except ImportError:
    _HAS_MQTT = False
    logger.debug("[Deps] paho-mqtt 库不可用，MQTT 客户端功能将禁用")

try:
    import psutil

    _HAS_PSUTIL = True
except ImportError:
    _HAS_PSUTIL = False
    logger.debug("[Deps] psutil 不可用，系统遥测将受限")


class MqttClientModule(SubModule):
    """
    :brief MQTT 客户端子模块
    :desc 管理 MQTT 连接、遥测发布、远程控制接收
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "mqtt_client"

        self._client: Optional[Any] = None
        self._device_id: str = ""
        self._broker_host: str = "localhost"
        self._broker_port: int = 1883
        self._keepalive: int = 60
        self._username: str = ""
        self._password: str = ""
        self._use_tls: bool = False
        self._topic_prefix: str = "ac_fs32"
        self._telemetry_interval: float = 5.0
        self._heartbeat_interval: float = 30.0
        self._connected: bool = False
        self._msg_sent: int = 0
        self._msg_received: int = 0
        self._telemetry_thread: Optional[threading.Thread] = None
        self._running: bool = False

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化 MQTT 客户端
        """
        if not _HAS_MQTT:
            self.stateStore.set(KEY_MQTT_CONNECTED, False)
            self.stateStore.set(KEY_MQTT_BROKER_URL, "")
            self.stateStore.set(KEY_MQTT_DEVICE_ID, "")
            self.stateStore.set(KEY_MQTT_MSG_SENT, 0)
            self.stateStore.set(KEY_MQTT_MSG_RECEIVED, 0)
            self.handle_error(
                ImportError("paho-mqtt 库未安装，MQTT 客户端将以降级模式禁用"),
                fatal=False,
                error_code="E1014",
            )
            return

        try:
            config = self._load_config("mqtt_client", kwargs)

            # 加载配置
            broker = config.get("broker", {})
            self._broker_host = broker.get("host", "localhost")
            self._broker_port = broker.get("port", 1883)
            self._keepalive = broker.get("keepalive", 60)
            self._username = broker.get("username", "")
            self._password = broker.get("password", "")
            self._use_tls = broker.get("use_tls", False)

            # Debug模式: 自动切换到本地 broker
            _PROD_HOSTS = ("fs.k1d.tech",)
            if self.is_debug() and self._broker_host in _PROD_HOSTS:
                self._broker_host = "localhost"
                self._broker_port = 1883
                self._use_tls = False
                logger.info("[MQTT] Debug模式: 自动切换到本地 broker localhost:1883")

            self._topic_prefix = config.get("topic_prefix", "ac_fs32")
            self._telemetry_interval = config.get("telemetry_interval", 5.0)
            self._heartbeat_interval = config.get("heartbeat_interval", 30.0)

            # 设备 ID：优先配置，否则根据平台生成
            self._device_id = config.get("device_id", "")
            if not self._device_id:
                platform_type = self.get_platform()
                platform_names = {0: "test", 1: "car"}
                prefix = platform_names.get(platform_type, "robot")
                self._device_id = f"{prefix}-{platform.node()[:8]}"

            # 创建 MQTT 客户端
            callback_api = mqtt.CallbackAPIVersion.VERSION2
            self._client = mqtt.Client(
                callback_api_version=callback_api,
                client_id=self._device_id,
                clean_session=True,
            )

            # 设置回调
            self._client.on_connect = self._on_connect
            self._client.on_disconnect = self._on_disconnect
            self._client.on_message = self._on_message

            # 认证
            if self._username:
                self._client.username_pw_set(self._username, self._password)

            # TLS
            if self._use_tls:
                self._client.tls_set()

            # 遗嘱消息（设备离线通知）
            status_topic = self._build_topic("status")
            will_payload = json.dumps(
                {
                    "online": False,
                    "device_id": self._device_id,
                    "timestamp": time.time(),
                }
            )
            self._client.will_set(status_topic, will_payload, qos=1, retain=True)

            # 初始化状态
            self.stateStore.set(KEY_MQTT_CONNECTED, False)
            self.stateStore.set(KEY_MQTT_BROKER_URL, f"{self._broker_host}:{self._broker_port}")
            self.stateStore.set(KEY_MQTT_DEVICE_ID, self._device_id)
            self.stateStore.set(KEY_MQTT_MSG_SENT, 0)
            self.stateStore.set(KEY_MQTT_MSG_RECEIVED, 0)

            # 订阅事件
            self.subscribe_events()

            # 连接 Broker（异步连接，on_connect 回调处理后续）
            self._running = True
            try:
                self._client.connect_async(
                    self._broker_host,
                    self._broker_port,
                    keepalive=self._keepalive,
                )
                self._client.loop_start()
            except Exception as e:
                logger.warning(f"[MQTT] 初始连接失败（将自动重连）: {e}")

            # 启动遥测线程
            self._telemetry_thread = threading.Thread(
                target=self._telemetry_loop,
                name="mqtt-telemetry",
                daemon=True,
            )
            self._telemetry_thread.start()

            self._initialized = True
            logger.info(f"[MQTT] 初始化完成 device_id={self._device_id} broker={self._broker_host}:{self._broker_port}")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E5001")

    def shutdown(self) -> None:
        """
        :brief 关闭 MQTT 客户端
        """
        self._running = False
        self.unsubscribe_events()

        if self._client:
            # 发布离线状态
            try:
                self._publish(
                    "status",
                    {"online": False, "device_id": self._device_id, "timestamp": time.time()},
                    qos=1,
                    retain=True,
                )
            except Exception as e:
                logger.debug(f"[Cleanup] 停止 MQTT 循环异常: {e}")

            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception as e:
                logger.debug(f"[Cleanup] 断开 MQTT 连接异常: {e}")
            self._client = None

        if self._telemetry_thread and self._telemetry_thread.is_alive():
            self._telemetry_thread.join(timeout=3.0)

        self._connected = False
        self.stateStore.set(KEY_MQTT_CONNECTED, False)
        self._initialized = False
        logger.info("[MQTT] 已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(TelemetryPublishEvent, self._on_telemetry_publish)
        self.eventBus.subscribe(RuntimeActionResultEvent, self._on_action_result_publish)
        self.eventBus.subscribe(BaseErrorEvent, self._on_system_error)
        self.eventBus.subscribe(RemoteRescueResultEvent, self._on_remote_rescue_result)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(TelemetryPublishEvent, self._on_telemetry_publish)
        self.eventBus.unsubscribe(RuntimeActionResultEvent, self._on_action_result_publish)
        self.eventBus.unsubscribe(BaseErrorEvent, self._on_system_error)
        self.eventBus.unsubscribe(RemoteRescueResultEvent, self._on_remote_rescue_result)

    # ============ MQTT 回调 ============

    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        """
        :brief MQTT 连接成功回调
        """
        if reason_code == 0:
            self._connected = True
            self._consecutive_failures = 0
            self.stateStore.set(KEY_MQTT_CONNECTED, True)
            logger.info(f"[MQTT] 已连接 Broker: {self._broker_host}:{self._broker_port}")

            # 订阅控制和配置 Topic
            control_topic = self._build_topic("control")
            config_topic = self._build_topic("config")
            client.subscribe(control_topic, qos=1)
            client.subscribe(config_topic, qos=1)
            logger.info(f"[MQTT] 已订阅: {control_topic}, {config_topic}")

            # 发布在线状态
            self._publish(
                "status",
                {
                    "online": True,
                    "device_id": self._device_id,
                    "platform": self.get_effective_platform(),
                    "timestamp": time.time(),
                },
                qos=1,
                retain=True,
            )

            # 发布连接事件
            self.eventBus.publish(
                MqttConnectedEvent(
                    source=self.module_name,
                    broker_url=f"{self._broker_host}:{self._broker_port}",
                    device_id=self._device_id,
                )
            )
        else:
            logger.error(f"[MQTT] 连接失败 reason_code={reason_code}")

    def _on_disconnect(self, client, userdata, flags, reason_code, properties=None) -> None:
        """
        :brief MQTT 断开回调
        :desc 快速失败超限后切换为每分钟慢速重试
        """
        self._connected = False
        self.stateStore.set(KEY_MQTT_CONNECTED, False)

        self._consecutive_failures = getattr(self, "_consecutive_failures", 0) + 1
        max_fast_failures = 5
        slow_retry_interval = 60.0
        will_reconnect = self._running

        if self._consecutive_failures <= 3 and self._running:
            logger.warning(
                f"[MQTT] 连接断开 reason_code={reason_code} ({self._consecutive_failures}/{max_fast_failures})"
            )
        elif self._consecutive_failures >= max_fast_failures and self._running:
            logger.warning(
                f"[MQTT] 连续 {self._consecutive_failures} 次快速重连失败，"
                f"切换为每 {int(slow_retry_interval)}s 慢速重试"
            )
            try:
                self._client.loop_stop()
            except Exception:
                pass
            # 定时器慢速重试
            import threading

            def _slow_retry():
                if not self._running or self._client is None:
                    return
                self._consecutive_failures = 0
                logger.info(f"[MQTT] 慢速重试：尝试重新连接 {self._broker_host}:{self._broker_port}")
                try:
                    self._client.loop_start()
                except Exception as e:
                    logger.debug(f"[MQTT] 慢速重试失败: {e}")

            t = threading.Timer(slow_retry_interval, _slow_retry)
            t.daemon = True
            t.start()

        self.eventBus.publish(
            MqttDisconnectedEvent(
                source=self.module_name,
                reason=str(reason_code),
                will_reconnect=will_reconnect,
            )
        )

    def _on_message(self, client, userdata, msg) -> None:
        """
        :brief MQTT 消息接收回调
        """
        self._msg_received += 1
        self.stateStore.set(KEY_MQTT_MSG_RECEIVED, self._msg_received)

        try:
            topic = msg.topic
            payload = json.loads(msg.payload.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            logger.warning(f"[MQTT] 消息解析失败: {e}")
            return

        # 路由消息到对应处理器
        control_topic = self._build_topic("control")
        config_topic = self._build_topic("config")

        if topic == control_topic:
            self._handle_control_message(payload)
        elif topic == config_topic:
            self._handle_config_message(payload)
        else:
            logger.debug(f"[MQTT] 未知 Topic: {topic}")

    # ============ 消息处理 ============

    def _handle_control_message(self, payload: Dict) -> None:
        """
        :brief 处理远程控制指令
        :param payload: 指令 JSON 数据
        """
        command_type = payload.get("op") or payload.get("command") or payload.get("action", "")
        command_id = payload.get("command_id", "")
        params = payload.get("params", {})

        if not command_type:
            logger.warning("[MQTT] 收到空控制指令")
            return

        logger.info(f"[MQTT] 收到控制指令: {command_type} params={params}")

        self.eventBus.publish(
            RemoteCommandEvent(
                source=self.module_name,
                command_type=command_type,
                command_id=command_id,
                params=params,
                device_id=self._device_id,
                auth=payload.get("auth", {}) if isinstance(payload.get("auth", {}), dict) else {},
                raw_payload=payload,
            )
        )
        if self._is_remote_rescue_command(command_type, payload):
            self.eventBus.publish(
                RemoteRescueCommandEvent(
                    source=self.module_name,
                    command_type=command_type,
                    command_id=command_id,
                    params=params if isinstance(params, dict) else {},
                    device_id=self._device_id,
                    operator_id=str(payload.get("operator_id", "")),
                    auth=payload.get("auth", {}) if isinstance(payload.get("auth", {}), dict) else {},
                    raw_payload=payload,
                )
            )
        self._publish_plan_for_remote_command(command_type, command_id, params, payload)

    def _publish_plan_for_remote_command(
        self,
        command_type: str,
        command_id: str,
        params: Dict[str, Any],
        payload: Dict[str, Any],
    ) -> None:
        """
        :brief 将云端下发的产品级 op 转入 PlanExecutor 执行链路
        :desc 仅生成候选与接受事件，真实能力、仲裁、适配器执行和结果由 PlanExecutor 负责。
        """
        if "." not in command_type:
            logger.warning("[MQTT] 远程指令不是产品级 op，跳过 PlanExecutor: %s", command_type)
            return

        request_id = payload.get("request_id") or command_id or uuid.uuid4().hex
        plan_id = payload.get("plan_id") or f"mqtt-{request_id}"
        step_id = command_id or f"{plan_id}:step-1"
        trace_id = payload.get("trace_id") or request_id
        candidate = PlanCandidateEvent(
            source=self.module_name,
            trace_id=trace_id,
            correlation_id=request_id,
            request_id=request_id,
            plan_id=plan_id,
            summary=payload.get("summary", command_type),
            risk_level=payload.get("risk_level", "needs_confirm"),
            confidence=float(payload.get("confidence", 1.0)),
            requires_confirmation=False,
            steps=[
                {
                    "id": step_id,
                    "op": command_type,
                    "params": params if isinstance(params, dict) else {},
                    "source_mode": payload.get("source_mode", "real"),
                }
            ],
        )
        self.eventBus.publish(candidate)
        self.eventBus.publish(
            PlanAcceptedEvent(
                source=self.module_name,
                trace_id=trace_id,
                correlation_id=request_id,
                causation_id=candidate.event_id,
                request_id=request_id,
                plan_id=plan_id,
                accepted_by=payload.get("accepted_by", "backend"),
                confirmation_id=payload.get("confirmation_id", command_id),
            )
        )

    @staticmethod
    def _is_remote_rescue_command(command_type: str, payload: Dict[str, Any]) -> bool:
        rescue_commands = {
            "get_logs",
            "restart_module",
            "dump_state",
            "full_restart",
            "enter_safe_mode",
            "exit_degraded",
        }
        return bool(payload.get("remote_rescue") or command_type in rescue_commands)

    def _handle_config_message(self, payload: Dict) -> None:
        """
        :brief 处理远程配置更新
        :param payload: 配置 JSON 数据
        """
        config_key = payload.get("key", "")
        config_value = payload.get("value", "")

        if not config_key:
            return

        logger.info(f"[MQTT] 收到配置更新: {config_key}")

        self.eventBus.publish(
            RemoteConfigUpdateEvent(
                source=self.module_name,
                config_key=config_key,
                config_value=json.dumps(config_value) if not isinstance(config_value, str) else config_value,
            )
        )

    # ============ 事件处理 ============

    def _on_telemetry_publish(self, event: TelemetryPublishEvent) -> None:
        """
        :brief 处理遥测发布请求
        """
        if not self._connected:
            return

        suffix = event.topic_suffix or "telemetry"
        self._publish(suffix, event.payload, qos=event.qos)

    def _on_system_error(self, event: BaseErrorEvent) -> None:
        """
        :brief 将系统错误事件转发到 MQTT
        """
        if not self._connected:
            return

        self._publish(
            "events",
            {
                "type": "error",
                "error_code": event.error_code,
                "module": event.source,
                "message": event.message,
                "timestamp": event.timestamp,
            },
            qos=1,
        )

    def _on_remote_rescue_result(self, event: RemoteRescueResultEvent) -> None:
        """
        :brief 将 RES-06 远程救援结果发布到 MQTT。
        """
        if not self._connected:
            return
        self._publish(
            "rescue/result",
            {
                "type": "remote_rescue_result",
                "command": event.command_type,
                "command_id": event.command_id,
                "success": event.success,
                "status": event.status,
                "message": event.message,
                "result": event.result,
                "device_id": event.device_id or self._device_id,
                "operator_id": event.operator_id,
                "error_code": event.error_code,
                "timestamp": event.timestamp,
            },
            qos=1,
        )

    def _on_action_result_publish(self, event: RuntimeActionResultEvent) -> None:
        """
        :brief 将机器人侧动作结果转发到后端 MQTT events topic
        """
        if not self._connected:
            return

        self._publish(
            "events",
            {
                "type": "action_result",
                "command_id": event.command_id,
                "op": event.op,
                "status": event.status,
                "message": event.message,
                "observation": event.observation,
                "elapsed_ms": event.elapsed_ms,
                "error_code": event.error_code,
                "trace_id": event.trace_id,
                "correlation_id": event.correlation_id,
                "source_mode": event.source_mode,
                "timestamp": event.timestamp,
            },
            qos=1,
        )

    # ============ 遥测循环 ============

    def _telemetry_loop(self) -> None:
        """
        :brief 周期性发布遥测数据
        """
        while self._running:
            if self._connected:
                try:
                    telemetry = self._collect_telemetry()
                    self._publish("telemetry", telemetry, qos=0)
                except Exception as e:
                    logger.error(f"[MQTT] 遥测发布失败: {e}")

            time.sleep(self._telemetry_interval)

    def _collect_telemetry(self) -> Dict[str, Any]:
        """
        :brief 采集系统遥测数据
        """
        data: Dict[str, Any] = {
            "device_id": self._device_id,
            "timestamp": time.time(),
        }

        # CPU 和内存
        if _HAS_PSUTIL:
            data["cpu_percent"] = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            data["memory_percent"] = mem.percent
            data["memory_available_mb"] = round(mem.available / 1024 / 1024, 1)

        # 电池（从 StateStore 获取，如果 motor_driver 有采集）
        battery = self.stateStore.get("hal.battery_mv")
        if battery is not None:
            data["battery_mv"] = battery

        # IMU（从 StateStore）
        imu = self.stateStore.get("hal.imu")
        if imu is not None:
            data["imu"] = imu

        return data

    # ============ 发布工具 ============

    def _publish(self, topic_suffix: str, payload: Dict, qos: int = 0, retain: bool = False) -> bool:
        """
        :brief 发布 MQTT 消息
        :param topic_suffix: Topic 后缀（如 "telemetry", "status"）
        :param payload: JSON 可序列化数据
        :param qos: QoS 级别 (0/1/2)
        :param retain: 是否保留消息
        :return: 是否成功
        """
        if not self._client or not self._connected:
            return False

        topic = self._build_topic(topic_suffix)

        try:
            result = self._client.publish(
                topic,
                json.dumps(payload, ensure_ascii=False),
                qos=qos,
                retain=retain,
            )
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                self._msg_sent += 1
                self.stateStore.set(KEY_MQTT_MSG_SENT, self._msg_sent)
                return True
            else:
                logger.warning(f"[MQTT] 发布失败 topic={topic} rc={result.rc}")
                return False
        except Exception as e:
            logger.error(f"[MQTT] 发布异常 topic={topic}: {e}")
            return False

    def _build_topic(self, suffix: str) -> str:
        """
        :brief 构建完整 MQTT Topic
        :param suffix: Topic 后缀
        :return: 如 "ac_fs32/car-001/telemetry"
        """
        return f"{self._topic_prefix}/{self._device_id}/{suffix}"
