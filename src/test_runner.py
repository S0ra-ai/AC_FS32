'''
:brief 硬件测试运行器
:desc
    通过 --test 参数运行各子系统的功能测试。
    支持 tts / asr / controller / all 四种测试模式，
    每个子测试完成后蜂鸣器短响确认。

:author AI
:date 2026/03/20
:version 1.1.0
:history
    1.1.0 - 2026/03/20
        :brief 修复 TTS 测试与启动播报竞争、去除冗余 start() 调用
    1.0.0 - 2026/03/20
        :brief 初始版本
'''
from __future__ import annotations

import time
import threading
from typing import TYPE_CHECKING

from sub.logger import Logger

if TYPE_CHECKING:
    from core import MainController

logger = Logger.get_logger("TestRunner")

# 测试用常量
_TEST_TTS_PHRASES = [
    "语音合成测试，一二三四五",
    "测试完成",
]

_CONTROLLER_STEPS = [
    {"name": "前进", "linear": 0.35, "angular": 0.0, "duration": 1.5},
    {"name": "后退", "linear": -0.35, "angular": 0.0, "duration": 1.5},
    {"name": "左转", "linear": 0.25, "angular": 0.8, "duration": 1.5},
    {"name": "右转", "linear": 0.25, "angular": -0.8, "duration": 1.5},
]


class TestRunner:
    '''
    :brief 硬件功能测试运行器
    '''

    def __init__(self, main: MainController):
        self.main = main
        self.motor = main.motor_driver

    def run(self, test_name: str) -> int:
        '''
        :brief 执行指定测试
        :param test_name: tts / asr / controller / all
        :return 退出码，0=全部通过
        '''
        tests = {
            "tts": self.test_tts,
            "asr": self.test_asr,
            "controller": self.test_controller,
        }

        if test_name == "all":
            targets = list(tests.values())
        else:
            targets = [tests[test_name]]

        # 等待启动播报完成，避免与测试竞争
        self._wait_tts_idle()

        failed = 0
        for fn in targets:
            try:
                ok = fn()
                if not ok:
                    failed += 1
            except Exception as exc:
                logger.exception(f"[Test] {fn.__name__} 异常: {exc}")
                failed += 1

        if failed:
            logger.error(f"[Test] 测试完成，{failed} 项失败")
        else:
            logger.info("[Test] 全部测试通过 ✓")
        return 1 if failed else 0

    # ── 蜂鸣器 ──

    def _buzzer_ok(self):
        '''
        :brief 成功提示音
        '''
        if self.motor:
            self.motor.set_buzzer(1500, 0.15)

    def _buzzer_fail(self):
        '''
        :brief 失败提示音（低频长响）
        '''
        if self.motor:
            self.motor.set_buzzer(500, 0.5)

    # ── TTS 测试 ──

    def test_tts(self) -> bool:
        '''
        :brief 语音合成测试
        :desc 合成并播放测试语音，等待完成
        '''
        logger.info("[Test] ===== TTS 语音合成测试 =====")

        tts = self.main.submodules.get("text_to_speech")
        if not tts:
            logger.error("[Test] TTS 模块未加载，请在 submodules.json 中启用 text_to_speech")
            self._buzzer_fail()
            return False

        for phrase in _TEST_TTS_PHRASES:
            logger.info(f"[Test] TTS 播放: '{phrase}'")
            ok = self._speak_and_wait(tts, phrase, timeout=15.0)
            if not ok:
                logger.error(f"[Test] TTS 播放失败: '{phrase}'")
                self._buzzer_fail()
                return False

            logger.info(f"[Test] TTS 播放完成 ✓: '{phrase}'")
            time.sleep(0.3)

        self._buzzer_ok()
        logger.info("[Test] TTS 测试通过 ✓")
        return True

    # ── ASR 测试 ──

    def test_asr(self) -> bool:
        '''
        :brief 语音识别测试
        :desc 录音 → 识别 → 显示结果
        '''
        logger.info("[Test] ===== ASR 语音识别测试 =====")

        vr = self.main.submodules.get("voice_recognition")
        if not vr:
            logger.error("[Test] 语音识别模块未加载，请在 submodules.json 中启用 voice_recognition")
            self._buzzer_fail()
            return False

        from sub.voice_recognition.events import VoiceRecognitionResultEvent

        # TTS 提示用户说话
        tts = self.main.submodules.get("text_to_speech")
        if tts:
            self._speak_and_wait(tts, "请对着麦克风说一句话")
            time.sleep(0.5)

        done_event = threading.Event()
        result_holder = [""]

        def _on_result(event: VoiceRecognitionResultEvent):
            result_holder[0] = event.text
            done_event.set()

        self.main.event_bus.subscribe(VoiceRecognitionResultEvent, _on_result)
        try:
            logger.info("[Test] 开始录音... 请说话")
            vr.start_recording()

            if not done_event.wait(timeout=10.0):
                logger.warning("[Test] 等待识别超时 (10s)，停止录音")
                vr.stop_recording()
                self._buzzer_fail()
                return False

            vr.stop_recording()
            text = result_holder[0]
            logger.info(f"[Test] 识别结果: '{text}'")

            if text:
                logger.info("[Test] ASR 测试通过 ✓")
                self._buzzer_ok()
                return True
            else:
                logger.warning("[Test] 识别结果为空")
                self._buzzer_fail()
                return False

        finally:
            self.main.event_bus.unsubscribe(VoiceRecognitionResultEvent, _on_result)

    # ── Controller 测试 ──

    def test_controller(self) -> bool:
        '''
        :brief 底盘控制测试
        :desc 依次执行前进、后退、左转、右转，每步完成蜂鸣器短响
        '''
        logger.info("[Test] ===== Controller 底盘控制测试 =====")

        ctrl = self.main.submodules.get("controller")
        if not ctrl:
            logger.error("[Test] 底盘控制模块未加载，请在 submodules.json 中启用 controller")
            self._buzzer_fail()
            return False

        if not hasattr(ctrl, 'move') or not hasattr(ctrl, 'stop'):
            logger.error("[Test] 控制器缺少 move/stop 方法")
            self._buzzer_fail()
            return False

        for step in _CONTROLLER_STEPS:
            name = step["name"]
            logger.info(f"[Test] {name}: linear={step['linear']}, angular={step['angular']}, {step['duration']}s")

            ok = ctrl.move(step["linear"], step["angular"])
            if not ok:
                logger.error(f"[Test] {name} 失败")
                ctrl.stop()
                self._buzzer_fail()
                return False

            time.sleep(step["duration"])
            ctrl.stop()
            logger.info(f"[Test] {name} 完成 ✓")
            self._buzzer_ok()
            time.sleep(0.5)

        logger.info("[Test] Controller 测试通过 ✓")
        return True

    # ── 工具方法 ──

    def _wait_tts_idle(self, timeout: float = 10.0):
        '''
        :brief 等待启动播报完成（TTS 状态变为 IDLE）
        '''
        tts = self.main.submodules.get("text_to_speech")
        if not tts or not hasattr(tts, '_state'):
            time.sleep(1.0)
            return

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if str(tts._state) != "SPEAKING" and str(getattr(tts, '_state', '')) != "TTSState.SPEAKING":
                return
            time.sleep(0.2)
        logger.warning("[Test] 等待启动播报超时，继续测试")

    def _speak_and_wait(self, tts, text: str, timeout: float = 10.0) -> bool:
        '''
        :brief 同步等待 TTS 播放完成
        :return True=播放成功
        '''
        from sub.text_to_speech.events import TTSSpeakEndEvent

        done_event = threading.Event()
        result_holder = [False]
        rid_holder = [None]

        def _on_done(event: TTSSpeakEndEvent):
            r = rid_holder[0]
            if r is not None and event.request_id == r:
                result_holder[0] = event.success
                done_event.set()

        # 先订阅再 speak，避免错过事件
        self.main.event_bus.subscribe(TTSSpeakEndEvent, _on_done)
        try:
            rid = tts.speak(text)
            if rid is None:
                logger.error("[Test] TTS speak() 返回 None（模块未启动？）")
                return False
            rid_holder[0] = rid

            if not done_event.wait(timeout=timeout):
                logger.warning(f"[Test] TTS 等待超时 ({timeout}s)")
                return False
            return result_holder[0]
        finally:
            self.main.event_bus.unsubscribe(TTSSpeakEndEvent, _on_done)
