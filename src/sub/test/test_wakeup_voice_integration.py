'''
:brief 唤醒词和语音识别联调测试
:desc 测试唤醒词检测模块和语音识别模块的联动功能
:author s0ra
:date 2026/01/06
:version 0.1.0
:history
    0.1.0 - 2026/01/06
        :brief First Commit
'''
import sys
import time
import queue
import threading
import logging
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from sub.logger import Logger
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core import discover_and_register_models, MODEL_REGISTRY, get_model_manager
from core.StreamChannel import StreamChannel
from sub.wakeup_word import (
    WakeupController,
    WakeupDetectedEvent,
    WakeupStateChangeEvent,
    WakeupStartEvent,
    WakeupStopEvent,
    KEY_WAKEUP_STATE,
    KEY_WAKEUP_WORD,
    KEY_WAKEUP_ENABLED,
    STATE_WAKEUP_IDLE,
    STATE_WAKEUP_LISTENING,
    STATE_WAKEUP_DETECTED,
)
from sub.voice_recognition import VoiceRecognition
from sub.voice_recognition.events import (
    VoiceRecognitionResultEvent,
    MicrophoneStartedEvent,
    MicrophoneStoppedEvent,
    ModelLoadedEvent,
    VoiceRecognitionStopEvent,
    ASRInterruptedEvent,
    ASRTimeoutEvent,
    ASRTextAvailableEvent,
)

logger = Logger.get_logger("TestWakeupVoiceIntegration")


class AudioStreamPublisher:
    '''
    :brief 音频流发布器（测试用）
    :desc 使用 PyAudio 采集麦克风音频并发布到 StreamChannel
    '''

    def __init__(self, channel: StreamChannel, sample_rate=16000, channels=1, chunk_size=1024):
        self._channel = channel
        self._sample_rate = sample_rate
        self._channels = channels
        self._chunk_size = chunk_size
        self._running = False
        self._thread = None
        self._stream = None
        self._pa = None

    def start(self) -> bool:
        try:
            import pyaudio
            self._pa = pyaudio.PyAudio()
            self._stream = self._pa.open(
                format=pyaudio.paInt16,
                channels=self._channels,
                rate=self._sample_rate,
                input=True,
                frames_per_buffer=self._chunk_size,
            )
            self._running = True
            self._thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._thread.start()
            return True
        except Exception as e:
            logger.error(f"音频流启动失败: {e}")
            return False

    def stop(self) -> bool:
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
        if self._pa:
            self._pa.terminate()
        return True

    def _capture_loop(self):
        while self._running:
            try:
                data = self._stream.read(self._chunk_size, exception_on_overflow=False)
                self._channel.put(data)
            except Exception:
                break


class IntegrationTester:
    '''
    :brief 唤醒词和语音识别联调测试器
    :desc 测试唤醒词检测触发语音识别的功能
    '''

    def __init__(self):
        '''
        :brief 初始化测试器
        '''
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()

        self.audio_stream_channel = StreamChannel(
            name="integration_audio_stream",
            maxsize=10,
            drop_oldest=True
        )

        self.received_events = []
        self.event_bus.subscribe(WakeupDetectedEvent, self._on_wakeup_detected)
        self.event_bus.subscribe(WakeupStateChangeEvent, self._on_state_change)
        self.event_bus.subscribe(VoiceRecognitionResultEvent, self._on_voice_result)
        self.event_bus.subscribe(MicrophoneStartedEvent, self._on_microphone_started)
        self.event_bus.subscribe(MicrophoneStoppedEvent, self._on_microphone_stopped)
        self.event_bus.subscribe(ModelLoadedEvent, self._on_model_loaded)
        self.event_bus.subscribe(ASRInterruptedEvent, self._on_asr_interrupted)
        self.event_bus.subscribe(ASRTimeoutEvent, self._on_asr_timeout)
        self.event_bus.subscribe(ASRTextAvailableEvent, self._on_asr_text_available)

        self.wakeup_controller = None
        self.voice_recognition = None
        self.audio_publisher = None

        self.wakeup_count = 0
        self.voice_recognition_count = 0

        logger.info("联调测试器初始化完成")

    def _on_wakeup_detected(self, event: WakeupDetectedEvent):
        '''
        :brief 接收唤醒词检测事件
        :param event: 唤醒词检测事件
        '''
        self.received_events.append(('wakeup_detected', event))
        self.wakeup_count += 1
        logger.info(f"✓ 唤醒词检测成功: '{event.wakeup_word}' (第{self.wakeup_count}次)")

    def _on_state_change(self, event: WakeupStateChangeEvent):
        '''
        :brief 接收状态变化事件
        :param event: 状态变化事件
        '''
        self.received_events.append(('state_change', event))
        logger.info(f"状态变化: {event.old_state} → {event.new_state}")

    def _on_voice_result(self, event: VoiceRecognitionResultEvent):
        '''
        :brief 接收语音识别结果事件
        :param event: 语音识别结果事件
        '''
        self.received_events.append(('voice_result', event))
        self.voice_recognition_count += 1
        logger.info(f"✓ 语音识别结果: '{event.text}' (置信度: {event.confidence:.2f}, data_id: {event.data_id})")

    def _on_microphone_started(self, event: MicrophoneStartedEvent):
        '''
        :brief 接收麦克风启动事件
        :param event: 麦克风启动事件
        '''
        self.received_events.append(('microphone_started', event))
        logger.info(f"麦克风已启动: 采样率={event.sample_rate}Hz, 通道数={event.channels}")

    def _on_microphone_stopped(self, event: MicrophoneStoppedEvent):
        '''
        :brief 接收麦克风停止事件
        :param event: 麦克风停止事件
        '''
        self.received_events.append(('microphone_stopped', event))
        logger.info(f"麦克风已停止: 原因={event.reason}")

    def _on_model_loaded(self, event: ModelLoadedEvent):
        '''
        :brief 接收模型加载完成事件
        :param event: 模型加载事件
        '''
        self.received_events.append(('model_loaded', event))
        logger.info(f"模型加载完成: {event.model_name} ({event.model_size}), 耗时={event.load_time:.2f}s")

    def _on_asr_interrupted(self, event: ASRInterruptedEvent):
        '''
        :brief 接收语音识别被打断事件
        :param event: 语音识别被打断事件
        '''
        self.received_events.append(('asr_interrupted', event))
        logger.info(f"✓ 语音识别被打断，data_id: {event.data_id}")

    def _on_asr_timeout(self, event: ASRTimeoutEvent):
        '''
        :brief 接收语音识别超时事件
        :param event: 语音识别超时事件
        '''
        self.received_events.append(('asr_timeout', event))
        logger.info(f"✓ 语音识别超时，data_id: {event.data_id}")

    def _on_asr_text_available(self, event: ASRTextAvailableEvent):
        '''
        :brief 接收语音识别文本可用事件
        :param event: 语音识别文本可用事件
        '''
        self.received_events.append(('asr_text_available', event))
        # 从data_buffer中获取识别结果
        text = self.data_buffer.get(event.data_id)
        logger.info(f"✓ 语音识别文本可用，data_id: {event.data_id}, 文本: '{text}'")
        self.voice_recognition_count += 1

    def initialize_modules(self):
        '''
        :brief 初始化唤醒词和语音识别模块
        '''
        try:
            logger.info("=" * 60)
            logger.info("初始化唤醒词检测模块")
            logger.info("=" * 60)

            self.wakeup_controller = WakeupController(
                self.event_bus,
                self.state_store,
                self.data_buffer,
                self.audio_stream_channel  # type: ignore
            )
            self.wakeup_controller.initialize()

            logger.info("唤醒词检测模块初始化成功")

            logger.info("=" * 60)
            logger.info("注册模型")
            logger.info("=" * 60)

            discover_and_register_models()
            logger.info("模型注册完成")

            model_manager = get_model_manager()
            models = model_manager.get_model_list()
            logger.info(f"已注册的模型: {models}")

            if "model_whisper" not in models:
                logger.error("model_whisper 模型未注册，无法继续")
                return False

            logger.info("=" * 60)
            logger.info("初始化语音识别模块")
            logger.info("=" * 60)

            self.voice_recognition = VoiceRecognition(
                self.event_bus,
                self.state_store,
                self.data_buffer,
                self.audio_stream_channel  # type: ignore
            )
            self.voice_recognition.initialize()

            logger.info("语音识别模块初始化成功")

            return True

        except Exception as e:
            logger.error(f"模块初始化失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def start_audio_stream(self) -> bool:
        '''
        :brief 启动音频流发布
        :return: 是否成功启动
        '''
        try:
            self.audio_publisher = AudioStreamPublisher(
                self.audio_stream_channel,
                sample_rate=16000,
                channels=1,
                chunk_size=1024
            )
            result = self.audio_publisher.start()
            if result:
                logger.info("音频流发布器启动成功")
            return result
        except Exception as e:
            logger.error(f"音频流启动失败: {e}")
            return False

    def start_wakeup_detection(self) -> bool:
        '''
        :brief 启动唤醒词检测
        :return: 是否成功启动
        '''
        try:
            self.event_bus.publish(WakeupStartEvent())
            time.sleep(0.5)

            state = self.state_store.get(KEY_WAKEUP_STATE)
            if state == STATE_WAKEUP_LISTENING:
                logger.info("唤醒词检测启动成功")
                return True
            else:
                logger.warning(f"唤醒词检测状态异常: {state}")
                return False
        except Exception as e:
            logger.error(f"唤醒词检测启动失败: {e}")
            return False

    def stop_wakeup_detection(self) -> bool:
        '''
        :brief 停止唤醒词检测
        :return: 是否成功停止
        '''
        try:
            self.event_bus.publish(WakeupStopEvent())
            time.sleep(0.5)

            state = self.state_store.get(KEY_WAKEUP_STATE)
            if state == STATE_WAKEUP_IDLE:
                logger.info("唤醒词检测停止成功")
                return True
            else:
                logger.warning(f"唤醒词检测状态异常: {state}")
                return False
        except Exception as e:
            logger.error(f"唤醒词检测停止失败: {e}")
            return False

    def stop_voice_recognition(self) -> bool:
        '''
        :brief 停止语音识别
        :return: 是否成功停止
        '''
        try:
            self.event_bus.publish(VoiceRecognitionStopEvent(reason="test_complete"))
            time.sleep(0.5)
            logger.info("语音识别停止成功")
            return True
        except Exception as e:
            logger.error(f"语音识别停止失败: {e}")
            return False

    def stop_audio_stream(self) -> bool:
        '''
        :brief 停止音频流发布
        :return: 是否成功停止
        '''
        try:
            if self.audio_publisher:
                self.audio_publisher.stop()
                logger.info("音频流发布器停止成功")
            return True
        except Exception as e:
            logger.error(f"音频流停止失败: {e}")
            return False

    def shutdown_modules(self):
        '''
        :brief 关闭所有模块
        '''
        try:
            logger.info("=" * 60)
            logger.info("关闭模块")
            logger.info("=" * 60)

            if self.wakeup_controller:
                self.wakeup_controller.shutdown()
                logger.info("唤醒词检测模块已关闭")

            if self.voice_recognition:
                self.voice_recognition.shutdown()
                logger.info("语音识别模块已关闭")

        except Exception as e:
            logger.error(f"模块关闭失败: {e}")

    def print_summary(self):
        '''
        :brief 打印测试总结
        '''
        logger.info("=" * 60)
        logger.info("测试总结")
        logger.info("=" * 60)
        logger.info(f"唤醒词检测次数: {self.wakeup_count}")
        logger.info(f"语音识别次数: {self.voice_recognition_count}")
        logger.info(f"接收到的事件总数: {len(self.received_events)}")

        if self.wakeup_count > 0 and self.voice_recognition_count > 0:
            logger.info("✓ 联调测试成功！唤醒词检测成功触发了语音识别")
        elif self.wakeup_count > 0:
            logger.info("⚠ 唤醒词检测成功，但语音识别未触发")
        else:
            logger.info("⚠ 未检测到唤醒词")
        logger.info("=" * 60)


def test_integration():
    '''
    :brief 执行联调测试
    '''
    tester = IntegrationTester()

    try:
        if not tester.initialize_modules():
            logger.error("模块初始化失败，测试终止")
            return

        if not tester.start_audio_stream():
            logger.error("音频流启动失败，测试终止")
            return

        if not tester.start_wakeup_detection():
            logger.error("唤醒词检测启动失败，测试终止")
            return

        logger.info("=" * 60)
        logger.info("联调测试开始")
        logger.info("=" * 60)
        logger.info("请说出唤醒词: '小车' 或 '小狗'")
        logger.info("检测到唤醒词后，语音识别将自动启动")
        logger.info("按 Ctrl+C 停止测试")
        logger.info("=" * 60)

        while True:
            try:
                time.sleep(1)
            except KeyboardInterrupt:
                logger.info("用户中断测试")
                break

    except KeyboardInterrupt:
        logger.info("用户中断测试")
    except Exception as e:
        logger.error(f"测试过程中发生错误: {e}")
        import traceback
        logger.error(traceback.format_exc())
    finally:
        tester.stop_wakeup_detection()
        tester.stop_voice_recognition()
        tester.stop_audio_stream()
        tester.shutdown_modules()
        tester.print_summary()


if __name__ == "__main__":
    test_integration()
