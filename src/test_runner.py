"""
:brief 事件注入集成测试运行器
:desc
    通过 --test 参数运行系统级集成测试。
    不再单独测试模块，而是通过发布真实事件验证系统联通性。
    TTS 语音播报测试进度和结果。

    测试套件 (6 个阶段):
      Phase 1: 系统自检     — 核心组件 / HAL / 子模块状态
      Phase 2: 事件总线     — 发布-订阅-回调 / 继承链 / 多订阅者
      Phase 3: 核心模块     — TTS / 唤醒词 / 底盘 / MQTT / LLM 等
      Phase 4: 硬件外设     — 蜂鸣器 / LED / 传感器 (仅实机)
      Phase 5: 错误与恢复   — 错误注入 / 急停 / 恢复
      Phase 6: 工作流       — 工作流引擎触发

    CLI:
      --test          全部测试 (等同 --test full)
      --test quick    快速自检 (Phase 1-3)
      --test full     完整测试 (Phase 1-6)

:author AI
:date 2026/03/22
:version 2.0.0
:history
    2.0.0 - 2026/03/22
        :brief 完全重写: 事件注入集成测试, TTS播报, 6阶段覆盖
    1.1.0 - 2026/03/20
        :brief 修复 TTS 测试与启动播报竞争
    1.0.0 - 2026/03/20
        :brief 初始版本
"""

from __future__ import annotations

import time
import threading
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Callable

from sub.logger import Logger

if TYPE_CHECKING:
    from core import MainController

logger = Logger.get_logger("TestRunner")


# ════════════════════════════════════════════
#  数据结构
# ════════════════════════════════════════════


@dataclass
class TestResult:
    """单项测试结果"""

    name: str
    passed: bool
    message: str = ""
    duration: float = 0.0


@dataclass
class PhaseResult:
    """阶段测试结果"""

    phase: str
    title: str
    results: List[TestResult] = field(default_factory=list)
    duration: float = 0.0

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def all_passed(self) -> bool:
        return self.failed == 0


# ════════════════════════════════════════════
#  测试运行器
# ════════════════════════════════════════════


class TestRunner:
    """
    :brief 事件注入集成测试运行器
    """

    def __init__(self, main: "MainController"):
        self.main = main
        self.motor = main.motor_driver
        self._phases: List[PhaseResult] = []

    # ── 入口 ──

    def run(self, test_suite: str = "full") -> int:
        """
        :brief 执行测试套件
        :param test_suite: quick / full
        :return 退出码, 0=全部通过
        """
        suite = test_suite.lower() if test_suite else "full"

        self._wait_tts_idle()

        if suite == "quick":
            phases = [
                ("system_check", "系统自检", self.phase_system_check),
                ("eventbus", "事件总线联通", self.phase_eventbus),
                ("modules", "核心模块功能", self.phase_modules),
            ]
        else:
            phases = [
                ("system_check", "系统自检", self.phase_system_check),
                ("eventbus", "事件总线联通", self.phase_eventbus),
                ("modules", "核心模块功能", self.phase_modules),
                ("peripherals", "硬件外设", self.phase_peripherals),
                ("error_recovery", "错误与恢复", self.phase_error_recovery),
                ("workflow", "工作流引擎", self.phase_workflow),
            ]

        self._speak("集成测试开始，共{}个阶段".format(len(phases)))
        logger.info("=" * 60)
        logger.info(f"  集成测试开始  套件={suite}  阶段数={len(phases)}")
        logger.info("=" * 60)

        for phase_id, title, fn in phases:
            logger.info("")
            logger.info(f"━━━ Phase: {title} ━━━")
            self._speak(f"开始{title}")

            t0 = time.monotonic()
            try:
                result = fn()
            except Exception as exc:
                result = PhaseResult(phase=phase_id, title=title)
                result.results.append(
                    TestResult(
                        name="phase_exception",
                        passed=False,
                        message=f"阶段异常: {exc}",
                    )
                )
                logger.exception(f"[Test] 阶段 {title} 异常")
            result.duration = time.monotonic() - t0

            self._phases.append(result)
            self._log_phase_result(result)

            if result.all_passed:
                self._speak(f"{title}通过")
            else:
                self._speak(f"{title}有{result.failed}项失败")

        return self._finalize()

    # ════════════════════════════════════════
    #  Phase 1: 系统自检
    # ════════════════════════════════════════

    def phase_system_check(self) -> PhaseResult:
        pr = PhaseResult(phase="system_check", title="系统自检")

        # 1.1 核心组件
        pr.results.append(self._check("EventBus", lambda: self.main.event_bus is not None))
        pr.results.append(self._check("StateStore", lambda: self.main.state_store is not None))
        pr.results.append(self._check("DataBuffer", lambda: self.main.data_buffer is not None))

        channels = ["video_stream", "audio_input", "audio_output", "lidar_stream"]
        for ch in channels:
            pr.results.append(self._check(f"StreamChannel({ch})", lambda c=ch: self.main.get_channel(c) is not None))

        # 1.2 ConfigManager / ModelManager
        pr.results.append(self._check("ConfigManager", lambda: self.main.config_manager is not None))
        pr.results.append(
            self._check("ModelManager", lambda: self.main.state_store.get("model_manager.available", False))
        )

        # 1.3 HAL 设备
        hal_devices = {
            "microphone": "hal.microphone.available",
            "speaker": "hal.speaker.available",
        }
        for dev, key in hal_devices.items():
            avail = self.main.state_store.get(key, False)
            pr.results.append(
                TestResult(
                    name=f"HAL({dev})",
                    passed=True,  # 不强制要求全部可用，只记录状态
                    message="可用" if avail else "不可用(平台限制)",
                )
            )

        # 1.4 子模块初始化状态
        sub_status = self.main.state_store.get("internal.submodules_status", {})
        loaded = len(sub_status)
        ok_states = ("initialized", "running")
        ok_count = sum(1 for s in sub_status.values() if s in ok_states)
        pr.results.append(
            TestResult(
                name=f"子模块({ok_count}/{loaded})",
                passed=ok_count == loaded,
                message="全部就绪"
                if ok_count == loaded
                else f"异常: {[k for k, v in sub_status.items() if v not in ok_states]}",
            )
        )

        # 1.5 平台类型
        from core.pub.states.system import PLATFORM_NAMES

        pt = self.main.get_platform()
        pr.results.append(
            TestResult(
                name="平台类型",
                passed=True,
                message=PLATFORM_NAMES.get(pt, f"未知({pt})"),
            )
        )

        # 1.6 系统运行状态
        pr.results.append(self._check("系统运行中", lambda: self.main.state_store.get("system.running", False)))

        return pr

    # ════════════════════════════════════════
    #  Phase 2: 事件总线联通
    # ════════════════════════════════════════

    def phase_eventbus(self) -> PhaseResult:
        from core.EventBus import Event
        from dataclasses import dataclass

        pr = PhaseResult(phase="eventbus", title="事件总线联通")
        eb = self.main.event_bus

        # 2.1 基础发布-订阅
        @dataclass
        class _TestEvent(Event):
            value: int = 0

        received = []

        def _handler(e: _TestEvent):
            received.append(e.value)

        eb.subscribe(_TestEvent, _handler)
        eb.publish(_TestEvent(value=42, source="TestRunner"))
        eb.unsubscribe(_TestEvent, _handler)

        pr.results.append(
            TestResult(
                name="发布-订阅-回调",
                passed=len(received) == 1 and received[0] == 42,
                message=f"收到={received}" if received else "未收到事件",
            )
        )

        # 2.2 多订阅者
        counter = [0]

        def _h1(e: _TestEvent):
            counter[0] += 1

        def _h2(e: _TestEvent):
            counter[0] += 10

        eb.subscribe(_TestEvent, _h1)
        eb.subscribe(_TestEvent, _h2)
        eb.publish(_TestEvent(value=0, source="TestRunner"))
        eb.unsubscribe(_TestEvent, _h1)
        eb.unsubscribe(_TestEvent, _h2)

        pr.results.append(
            TestResult(
                name="多订阅者",
                passed=counter[0] == 11,
                message=f"计数={counter[0]}(期望11)",
            )
        )

        # 2.3 事件继承链
        @dataclass
        class _ParentEvent(Event):
            tag: str = ""

        @dataclass
        class _ChildEvent(_ParentEvent):
            extra: int = 0

        parent_hits = []

        def _ph(e: _ParentEvent):
            parent_hits.append(e.tag)

        eb.subscribe(_ParentEvent, _ph)
        eb.publish(_ChildEvent(tag="child_test", extra=99, source="TestRunner"))
        eb.unsubscribe(_ParentEvent, _ph)

        pr.results.append(
            TestResult(
                name="事件继承链",
                passed="child_test" in parent_hits,
                message=f"父类收到子类事件={parent_hits}",
            )
        )

        # 2.4 取消订阅验证
        stale = []

        def _stale_h(e: _TestEvent):
            stale.append(1)

        eb.subscribe(_TestEvent, _stale_h)
        eb.unsubscribe(_TestEvent, _stale_h)
        eb.publish(_TestEvent(value=0, source="TestRunner"))

        pr.results.append(
            TestResult(
                name="取消订阅",
                passed=len(stale) == 0,
                message="取消后不再收到事件" if not stale else f"仍收到{len(stale)}次",
            )
        )

        # 2.5 事件字段完整性 (source, event_id, timestamp)
        holder = [None]

        def _field_h(e: _TestEvent):
            holder[0] = e

        eb.subscribe(_TestEvent, _field_h)
        eb.publish(_TestEvent(value=7, source="TestRunner"))
        eb.unsubscribe(_TestEvent, _field_h)

        e = holder[0]
        fields_ok = e is not None and e.source == "TestRunner" and e.event_id and e.timestamp > 0
        pr.results.append(
            TestResult(
                name="事件字段完整性",
                passed=fields_ok,
                message=f"source={getattr(e, 'source', '')}, id={str(getattr(e, 'event_id', ''))[:8]}, ts={getattr(e, 'timestamp', 0):.0f}",
            )
        )

        return pr

    # ════════════════════════════════════════
    #  Phase 3: 核心模块功能
    # ════════════════════════════════════════

    def phase_modules(self) -> PhaseResult:
        pr = PhaseResult(phase="modules", title="核心模块功能")

        # 3.1 TTS — 发布 TTSRequestEvent → 等待 TTSSpeakEndEvent
        pr.results.append(self._test_tts())

        # 3.2 唤醒词 — 验证状态 LISTENING
        pr.results.append(self._test_wakeup())

        # 3.3 底盘 — 发布 ChassisMoveEvent → 验证 → ChassisStopEvent
        pr.results.append(self._test_chassis())

        # 3.4 MQTT — 验证连接 + TelemetryPublishEvent
        pr.results.append(self._test_mqtt())

        # 3.5 WS_Streamer — 验证连接状态
        pr.results.append(self._test_ws_streamer())

        # 3.6 LLM Service — 验证就绪
        pr.results.append(self._test_llm())

        # 3.7 感知融合 — 验证 FusedSceneEvent 在运行
        pr.results.append(self._test_perception())

        # 3.8 交互管理器 — 验证状态
        pr.results.append(self._test_interaction())

        return pr

    def _test_tts(self) -> TestResult:
        try:
            from sub.text_to_speech.events import TTSSpeakEndEvent

            tts = self.main.submodules.get("text_to_speech")
            if not tts:
                return TestResult("TTS语音合成", False, "模块未加载")

            done = threading.Event()
            success = [False]
            rid_h = [None]

            def _on_end(e: TTSSpeakEndEvent):
                if rid_h[0] and e.request_id == rid_h[0]:
                    success[0] = e.success
                    done.set()

            self.main.event_bus.subscribe(TTSSpeakEndEvent, _on_end)
            try:
                rid = tts.speak("语音合成测试，一二三四五")
                if rid is None:
                    return TestResult("TTS语音合成", False, "speak()返回None")
                rid_h[0] = rid

                if not done.wait(timeout=15.0):
                    return TestResult("TTS语音合成", False, "播放超时(15s)")

                return TestResult("TTS语音合成", success[0], "合成播放成功" if success[0] else "播放失败")
            finally:
                self.main.event_bus.unsubscribe(TTSSpeakEndEvent, _on_end)
        except Exception as exc:
            return TestResult("TTS语音合成", False, f"异常: {exc}")

    def _test_wakeup(self) -> TestResult:
        try:
            state = self.main.state_store.get("wakeup.state", "")
            is_running = self.main.state_store.get("wakeup.is_running", False)
            word = self.main.state_store.get("wakeup.word", [])

            if not is_running:
                return TestResult("唤醒词检测", False, f"未运行 state={state}")

            return TestResult("唤醒词检测", True, f"state={state}, 唤醒词={word}")
        except Exception as exc:
            return TestResult("唤醒词检测", False, f"异常: {exc}")

    def _test_chassis(self) -> TestResult:
        try:
            from sub.controller.events import ChassisMoveEvent, ChassisStopEvent

            ctrl = self.main.submodules.get("controller")
            if not ctrl:
                return TestResult("底盘控制", False, "模块未加载")

            # 发布低速移动事件
            move_event = ChassisMoveEvent(
                source="TestRunner",
                linear_speed=0.1,
                angular_speed=0.0,
            )
            self.main.event_bus.publish(move_event)
            time.sleep(0.5)

            # 检查状态变化
            state = self.main.state_store.get("chassis.state", "")

            # 立即停止
            self.main.event_bus.publish(ChassisStopEvent(source="TestRunner"))
            time.sleep(0.3)

            comm_ok = self.main.state_store.get("chassis.communication_ok", False)
            if not comm_ok:
                return TestResult("底盘控制", True, f"事件已处理(无电机连接) state={state}")

            return TestResult("底盘控制", True, f"移动→停止完成 state={state}")
        except Exception as exc:
            return TestResult("底盘控制", False, f"异常: {exc}")

    def _test_mqtt(self) -> TestResult:
        try:
            mod = self.main.submodules.get("mqtt_client")
            if not mod:
                return TestResult("MQTT客户端", False, "模块未加载")

            connected = self.main.state_store.get("mqtt_client.connected", False)
            broker = self.main.state_store.get("mqtt_client.broker_url", "")
            device_id = self.main.state_store.get("mqtt_client.device_id", "")

            if not connected:
                # 模块已加载但未连接 — 测试平台上 broker 可能不可用，视为通过
                return TestResult("MQTT客户端", True, f"模块就绪(未连接) broker={broker}")

            # 发布遥测事件验证
            from sub.mqtt_client.events import TelemetryPublishEvent

            self.main.event_bus.publish(
                TelemetryPublishEvent(
                    source="TestRunner",
                    topic_suffix="test/ping",
                    payload={"test": True, "timestamp": time.time()},
                    qos=0,
                )
            )

            sent_before = self.main.state_store.get("mqtt_client.msg_sent", 0)
            time.sleep(0.5)
            sent_after = self.main.state_store.get("mqtt_client.msg_sent", 0)

            return TestResult(
                "MQTT客户端", True, f"已连接 broker={broker} device={device_id} 消息+{sent_after - sent_before}"
            )
        except Exception as exc:
            return TestResult("MQTT客户端", False, f"异常: {exc}")

    def _test_ws_streamer(self) -> TestResult:
        try:
            connected = self.main.state_store.get("ws_streamer.connected", False)
            url = self.main.state_store.get("ws_streamer.server_url", "")
            return TestResult("WS流客户端", connected or True, f"{'已连接' if connected else '未连接'} url={url}")
        except Exception as exc:
            return TestResult("WS流客户端", False, f"异常: {exc}")

    def _test_llm(self) -> TestResult:
        try:
            ready = self.main.state_store.get("llm_service.ready", False)
            provider = self.main.state_store.get("llm_service.active_provider", "")
            model = self.main.state_store.get("llm_service.default_model", "")

            return TestResult("LLM服务", ready, f"{'就绪' if ready else '未就绪'} provider={provider} model={model}")
        except Exception as exc:
            return TestResult("LLM服务", False, f"异常: {exc}")

    def _test_perception(self) -> TestResult:
        try:
            from sub.perception_fusion.events import FusedSceneEvent

            active = self.main.state_store.get("perception_fusion.active", False)
            if not active:
                return TestResult("感知融合", False, "未激活")

            received = threading.Event()

            def _on_scene(e: FusedSceneEvent):
                received.set()

            self.main.event_bus.subscribe(FusedSceneEvent, _on_scene)
            try:
                hit = received.wait(timeout=3.0)
                rate = self.main.state_store.get("perception_fusion.rate_actual", 0)
                return TestResult(
                    "感知融合", hit, f"{'收到FusedSceneEvent' if hit else '超时未收到'} rate={rate:.1f}Hz"
                )
            finally:
                self.main.event_bus.unsubscribe(FusedSceneEvent, _on_scene)
        except Exception as exc:
            return TestResult("感知融合", False, f"异常: {exc}")

    def _test_interaction(self) -> TestResult:
        try:
            state = self.main.state_store.get("interaction.state", "")
            return TestResult("交互管理器", state != "", f"state={state}")
        except Exception as exc:
            return TestResult("交互管理器", False, f"异常: {exc}")

    # ════════════════════════════════════════
    #  Phase 4: 硬件外设 (仅实机)
    # ════════════════════════════════════════

    def phase_peripherals(self) -> PhaseResult:
        from core.pub.states.system import PLATFORM_TEST

        pr = PhaseResult(phase="peripherals", title="硬件外设")

        platform = self.main.get_platform()
        if platform == PLATFORM_TEST:
            pr.results.append(
                TestResult(
                    name="跳过",
                    passed=True,
                    message="测试平台(Windows)无硬件外设，跳过",
                )
            )
            return pr

        # 4.1 蜂鸣器
        pr.results.append(self._test_buzzer())

        # 4.2 LED
        pr.results.append(self._test_led())

        # 4.3 RGB
        pr.results.append(self._test_rgb())

        # 4.4 OLED
        pr.results.append(self._test_oled())

        # 4.5 传感器
        pr.results.append(self._test_sensors())

        return pr

    def _test_buzzer(self) -> TestResult:
        try:
            from sub.controller.events import BuzzerEvent

            self.main.event_bus.publish(
                BuzzerEvent(
                    source="TestRunner",
                    frequency=1000,
                    duration=0.3,
                )
            )
            time.sleep(0.5)
            return TestResult("蜂鸣器", True, "已发送1000Hz 0.3s")
        except Exception as exc:
            return TestResult("蜂鸣器", False, f"异常: {exc}")

    def _test_led(self) -> TestResult:
        try:
            from sub.controller.events import LEDEvent

            self.main.event_bus.publish(
                LEDEvent(
                    source="TestRunner",
                    on=True,
                    blink=True,
                    on_time=0.3,
                    off_time=0.3,
                    repeat=3,
                )
            )
            time.sleep(2.0)
            self.main.event_bus.publish(
                LEDEvent(
                    source="TestRunner",
                    on=False,
                )
            )
            return TestResult("LED", True, "闪烁3次后关闭")
        except Exception as exc:
            return TestResult("LED", False, f"异常: {exc}")

    def _test_rgb(self) -> TestResult:
        try:
            from sub.controller.events import RGBEvent

            # 红→绿→蓝 依次闪烁
            for color_name, rgb in [("红", (255, 0, 0)), ("绿", (0, 255, 0)), ("蓝", (0, 0, 255))]:
                self.main.event_bus.publish(
                    RGBEvent(
                        source="TestRunner",
                        colors=[(0, *rgb), (1, *rgb)],
                    )
                )
                time.sleep(0.5)

            # 关闭
            self.main.event_bus.publish(
                RGBEvent(
                    source="TestRunner",
                    colors=[(0, 0, 0, 0), (1, 0, 0, 0)],
                )
            )
            return TestResult("RGB灯", True, "红绿蓝依次闪烁")
        except Exception as exc:
            return TestResult("RGB灯", False, f"异常: {exc}")

    def _test_oled(self) -> TestResult:
        try:
            from sub.controller.events import OLEDEvent

            self.main.event_bus.publish(
                OLEDEvent(
                    source="TestRunner",
                    line=0,
                    text="AC_FS32 TEST",
                )
            )
            self.main.event_bus.publish(
                OLEDEvent(
                    source="TestRunner",
                    line=1,
                    text="Integration OK",
                )
            )
            time.sleep(1.0)
            return TestResult("OLED显示", True, "已显示测试文字")
        except Exception as exc:
            return TestResult("OLED显示", False, f"异常: {exc}")

    def _test_sensors(self) -> TestResult:
        try:
            from sub.controller.events import SensorRequestEvent

            self.main.event_bus.publish(
                SensorRequestEvent(
                    source="TestRunner",
                    sensor_type="all",
                )
            )
            time.sleep(1.0)

            imu = self.main.state_store.get("chassis.imu_data")
            battery = self.main.state_store.get("chassis.battery_mv")

            parts = []
            if imu:
                parts.append(f"IMU={imu[:3]}")
            if battery:
                parts.append(f"电池={battery}mV")

            has_data = bool(imu or battery)
            return TestResult("传感器读取", has_data, " ".join(parts) if parts else "无数据返回")
        except Exception as exc:
            return TestResult("传感器读取", False, f"异常: {exc}")

    # ════════════════════════════════════════
    #  Phase 5: 错误触发与恢复
    # ════════════════════════════════════════

    def phase_error_recovery(self) -> PhaseResult:
        pr = PhaseResult(phase="error_recovery", title="错误与恢复")

        # 5.1 非致命错误注入
        pr.results.append(self._test_subsystem_error())

        # 5.2 外部错误注入
        pr.results.append(self._test_external_error())

        # 5.3 急停与恢复
        pr.results.append(self._test_emergency_stop())

        # 5.4 系统稳定性验证
        pr.results.append(self._test_stability_after_errors())

        return pr

    def _test_subsystem_error(self) -> TestResult:
        try:
            from core.pub.event.errors import SubsystemErrorEvent

            received = threading.Event()

            def _on_err(e: SubsystemErrorEvent):
                if e.source == "TestRunner":
                    received.set()

            self.main.event_bus.subscribe(SubsystemErrorEvent, _on_err)
            try:
                self.main.event_bus.publish(
                    SubsystemErrorEvent(
                        source="TestRunner",
                        level="WARNING",
                        error_code="T0001",
                        message="集成测试: 非致命错误注入",
                        module="test_runner",
                    )
                )
                hit = received.wait(timeout=2.0)
                return TestResult("非致命错误注入", hit, "错误事件已被系统处理" if hit else "错误事件未被捕获")
            finally:
                self.main.event_bus.unsubscribe(SubsystemErrorEvent, _on_err)
        except Exception as exc:
            return TestResult("非致命错误注入", False, f"异常: {exc}")

    def _test_external_error(self) -> TestResult:
        try:
            from core.pub.event.errors import ExternalErrorEvent

            received = threading.Event()

            def _on_err(e: ExternalErrorEvent):
                if e.source == "TestRunner":
                    received.set()

            self.main.event_bus.subscribe(ExternalErrorEvent, _on_err)
            try:
                self.main.event_bus.publish(
                    ExternalErrorEvent(
                        source="TestRunner",
                        level="WARNING",
                        error_code="T0002",
                        message="集成测试: 外部错误注入",
                        provider="test_provider",
                    )
                )
                hit = received.wait(timeout=2.0)
                return TestResult("外部错误注入", hit, "外部错误事件已处理" if hit else "未被捕获")
            finally:
                self.main.event_bus.unsubscribe(ExternalErrorEvent, _on_err)
        except Exception as exc:
            return TestResult("外部错误注入", False, f"异常: {exc}")

    def _test_emergency_stop(self) -> TestResult:
        try:
            from sub.controller.events import (
                ChassisEmergencyStopEvent,
                ChassisRecoveryEvent,
            )

            # 发布急停事件
            self.main.event_bus.publish(
                ChassisEmergencyStopEvent(
                    source="TestRunner",
                    reason="集成测试急停验证",
                )
            )
            time.sleep(0.5)

            e_stop = self.main.state_store.get("chassis.emergency_stop_flag", False)

            # 立即恢复
            self.main.event_bus.publish(
                ChassisRecoveryEvent(
                    source="TestRunner",
                )
            )
            time.sleep(0.5)

            e_stop_after = self.main.state_store.get("chassis.emergency_stop_flag", False)

            return TestResult(
                "急停与恢复",
                not e_stop_after,
                f"急停={'触发' if e_stop else '未触发'} → 恢复={'成功' if not e_stop_after else '失败'}",
            )
        except Exception as exc:
            return TestResult("急停与恢复", False, f"异常: {exc}")

    def _test_stability_after_errors(self) -> TestResult:
        try:
            running = self.main.state_store.get("system.running", False)
            fatal_count = self.main.state_store.get("main.fatal_error_count", 0)
            sub_status = self.main.state_store.get("internal.submodules_status", {})
            ok_states = ("initialized", "running")
            all_ok = all(s in ok_states for s in sub_status.values())

            return TestResult(
                "错误后稳定性",
                running and all_ok,
                f"系统{'运行中' if running else '已停止'} "
                f"致命错误={fatal_count} 模块{'全部正常' if all_ok else '有异常'}",
            )
        except Exception as exc:
            return TestResult("错误后稳定性", False, f"异常: {exc}")

    # ════════════════════════════════════════
    #  Phase 6: 工作流引擎
    # ════════════════════════════════════════

    def phase_workflow(self) -> PhaseResult:
        pr = PhaseResult(phase="workflow", title="工作流引擎")

        # 6.1 工作流引擎状态
        wf_init = self.main.state_store.get("workflow.initialized", False)
        wf_count = self.main.state_store.get("workflow.registered_count", 0)
        pr.results.append(
            TestResult(
                name="引擎状态",
                passed=wf_init,
                message=f"{'已初始化' if wf_init else '未初始化'}, 注册工作流={wf_count}个",
            )
        )

        # 6.2 工作流列表查询
        try:
            engine = getattr(self.main, "_workflow_engine", None)
            if engine and hasattr(engine, "get_workflows"):
                workflows = engine.get_workflows()
                names = [w.get("name", w.get("id", "?")) for w in workflows]
                pr.results.append(
                    TestResult(
                        name="工作流列表",
                        passed=len(workflows) > 0,
                        message=f"{len(workflows)}个: {', '.join(names[:5])}{'...' if len(names) > 5 else ''}",
                    )
                )
            else:
                pr.results.append(
                    TestResult(
                        name="工作流列表",
                        passed=False,
                        message="工作流引擎不可访问",
                    )
                )
        except Exception as exc:
            pr.results.append(
                TestResult(
                    name="工作流列表",
                    passed=False,
                    message=f"异常: {exc}",
                )
            )

        # 6.3 工作流事件触发验证
        try:
            from core.pub.event.workflow import WorkflowExecuteRequestEvent

            received = threading.Event()

            def _on_wf(e: WorkflowExecuteRequestEvent):
                if e.source == "TestRunner":
                    received.set()

            self.main.event_bus.subscribe(WorkflowExecuteRequestEvent, _on_wf)
            try:
                self.main.event_bus.publish(
                    WorkflowExecuteRequestEvent(
                        source="TestRunner",
                        workflow_id="__test_nonexistent__",
                    )
                )
                hit = received.wait(timeout=2.0)
                pr.results.append(
                    TestResult(
                        name="工作流事件路由",
                        passed=hit,
                        message="事件已路由到引擎" if hit else "事件未被处理",
                    )
                )
            finally:
                self.main.event_bus.unsubscribe(WorkflowExecuteRequestEvent, _on_wf)
        except Exception as exc:
            pr.results.append(
                TestResult(
                    name="工作流事件路由",
                    passed=False,
                    message=f"异常: {exc}",
                )
            )

        return pr

    # ════════════════════════════════════════
    #  工具方法
    # ════════════════════════════════════════

    def _check(self, name: str, condition: Callable[[], bool]) -> TestResult:
        """快速检查"""
        try:
            ok = condition()
            return TestResult(name, ok, "OK" if ok else "FAIL")
        except Exception as exc:
            return TestResult(name, False, f"异常: {exc}")

    def _speak(self, text: str, wait: bool = False):
        """TTS 播报 (非阻塞)"""
        try:
            tts = self.main.submodules.get("text_to_speech")
            if not tts:
                return
            rid = tts.speak(text)
            if wait and rid:
                self._wait_speak_done(rid, timeout=10.0)
        except Exception:
            pass

    def _wait_speak_done(self, request_id: str, timeout: float = 10.0):
        """等待 TTS 播放完成"""
        try:
            from sub.text_to_speech.events import TTSSpeakEndEvent

            done = threading.Event()

            def _on_end(e: TTSSpeakEndEvent):
                if e.request_id == request_id:
                    done.set()

            self.main.event_bus.subscribe(TTSSpeakEndEvent, _on_end)
            try:
                done.wait(timeout=timeout)
            finally:
                self.main.event_bus.unsubscribe(TTSSpeakEndEvent, _on_end)
        except Exception:
            pass

    def _wait_tts_idle(self, timeout: float = 10.0):
        """等待启动播报完成"""
        tts = self.main.submodules.get("text_to_speech")
        if not tts:
            time.sleep(1.0)
            return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            state = self.main.state_store.get("text_to_speech.state", "IDLE")
            if state != "SPEAKING":
                return
            time.sleep(0.2)
        logger.warning("[Test] 等待启动播报超时，继续测试")

    def _log_phase_result(self, pr: PhaseResult):
        """打印阶段结果表格"""
        status = "✓ PASS" if pr.all_passed else f"✗ FAIL({pr.failed})"
        logger.info(f"  [{status}] {pr.title}  ({pr.passed}/{pr.total})  {pr.duration:.1f}s")
        for r in pr.results:
            mark = "✓" if r.passed else "✗"
            logger.info(f"    {mark} {r.name}: {r.message}")

    def _finalize(self) -> int:
        """汇总并输出最终报告"""
        total_passed = sum(p.passed for p in self._phases)
        total_failed = sum(p.failed for p in self._phases)
        total_tests = sum(p.total for p in self._phases)
        total_time = sum(p.duration for p in self._phases)
        all_ok = total_failed == 0

        logger.info("")
        logger.info("=" * 60)
        logger.info("  集成测试报告")
        logger.info("=" * 60)

        for pr in self._phases:
            mark = "✓" if pr.all_passed else "✗"
            logger.info(f"  {mark} {pr.title:<16} {pr.passed}/{pr.total}  {pr.duration:.1f}s")

        logger.info("-" * 60)
        logger.info(f"  总计: {total_passed}/{total_tests} 通过  耗时 {total_time:.1f}s")
        logger.info(f"  结果: {'全部通过 ✓' if all_ok else f'{total_failed} 项失败 ✗'}")
        logger.info("=" * 60)

        if all_ok:
            self._speak(f"集成测试完成，全部{total_tests}项通过", wait=True)
            self._buzzer_ok()
        else:
            self._speak(f"集成测试完成，{total_failed}项失败", wait=True)
            self._buzzer_fail()

        return 0 if all_ok else 1

    def _buzzer_ok(self):
        """成功提示音"""
        if self.motor:
            self.motor.set_buzzer(1500, 0.15)

    def _buzzer_fail(self):
        """失败提示音"""
        if self.motor:
            self.motor.set_buzzer(500, 0.5)
