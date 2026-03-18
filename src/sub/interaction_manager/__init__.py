'''
:brief 交互管理器子模块
:desc 编排语音交互流水线：唤醒词 → TTS提示 → ASR → LLM → 动作 → TTS反馈。
      使用状态机管理交互生命周期，支持多轮对话。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
import threading
from typing import Any, Dict, Optional

from core.init.submod import SubModule
from sub.logger import Logger

from sub.interaction_manager.events import InteractionStateChangeEvent
from sub.interaction_manager.states import (
    KEY_INTERACTION_STATE,
    KEY_INTERACTION_MULTI_TURN_ACTIVE,
    KEY_INTERACTION_LAST_USER_TEXT,
    STATE_IDLE,
    STATE_AWAKENED,
    STATE_LISTENING,
    STATE_PROCESSING,
    STATE_RESPONDING,
)

logger = Logger.get_logger("InteractionManager")

# 默认配置
_DEFAULTS = {
    "multi_turn_enabled": True,
    "multi_turn_timeout": 15.0,
    "wakeup_prompt": "我在听",
    "timeout_prompt": "没有听到你说话",
    "error_prompt": "出了点问题，请再试一次",
    "goodbye_prompt": "好的，有需要再叫我",
    "include_vision": False,
}


class InteractionManager(SubModule):
    '''
    :brief 交互管理器
    :desc 管理语音交互状态机，编排唤醒、ASR、LLM、TTS 之间的流转
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "interaction_manager"

        self._state: str = STATE_IDLE
        self._lock = threading.Lock()
        self._multi_turn_timer: Optional[threading.Timer] = None
        self._current_config: Dict[str, Any] = dict(_DEFAULTS)

    # ============ 生命周期 ============

    def initialize(self, **kwargs: Any) -> None:
        '''
        :brief 初始化交互管理器
        :desc 加载配置、设置初始状态、订阅事件
        '''
        config = self._load_config("interaction_manager", overrides=kwargs, defaults=_DEFAULTS)
        self._current_config = config

        self._state = STATE_IDLE
        self.stateStore.set(KEY_INTERACTION_STATE, STATE_IDLE)
        self.stateStore.set(KEY_INTERACTION_MULTI_TURN_ACTIVE, False)
        self.stateStore.set(KEY_INTERACTION_LAST_USER_TEXT, "")

        self.subscribe_events()
        self._initialized = True
        logger.info("[Interaction] 交互管理器初始化完成")

    def shutdown(self) -> None:
        '''
        :brief 关闭交互管理器
        '''
        with self._lock:
            self._cancel_multi_turn_timer()
        self.unsubscribe_events()
        self._initialized = False
        logger.info("[Interaction] 交互管理器已关闭")

    def restart(self, **kwargs: Any) -> None:
        '''
        :brief 重启交互管理器
        '''
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        from sub.wakeup_word.events import WakeupDetectedEvent
        from sub.voice_recognition.events import (
            VoiceRecognitionResultEvent,
            ASRTimeoutEvent,
            ASRNoSpeechDetectedEvent,
        )
        from core.pub.event.ai import AgentResponseEvent
        from sub.text_to_speech.events import TTSSpeakEndEvent

        self.eventBus.subscribe(WakeupDetectedEvent, self._on_wakeup_detected)
        self.eventBus.subscribe(VoiceRecognitionResultEvent, self._on_voice_result)
        self.eventBus.subscribe(ASRTimeoutEvent, self._on_asr_timeout)
        self.eventBus.subscribe(ASRNoSpeechDetectedEvent, self._on_no_speech)
        self.eventBus.subscribe(AgentResponseEvent, self._on_agent_response)
        self.eventBus.subscribe(TTSSpeakEndEvent, self._on_tts_end)

    def unsubscribe_events(self) -> None:
        from sub.wakeup_word.events import WakeupDetectedEvent
        from sub.voice_recognition.events import (
            VoiceRecognitionResultEvent,
            ASRTimeoutEvent,
            ASRNoSpeechDetectedEvent,
        )
        from core.pub.event.ai import AgentResponseEvent
        from sub.text_to_speech.events import TTSSpeakEndEvent

        self.eventBus.unsubscribe(WakeupDetectedEvent, self._on_wakeup_detected)
        self.eventBus.unsubscribe(VoiceRecognitionResultEvent, self._on_voice_result)
        self.eventBus.unsubscribe(ASRTimeoutEvent, self._on_asr_timeout)
        self.eventBus.unsubscribe(ASRNoSpeechDetectedEvent, self._on_no_speech)
        self.eventBus.unsubscribe(AgentResponseEvent, self._on_agent_response)
        self.eventBus.unsubscribe(TTSSpeakEndEvent, self._on_tts_end)

    # ============ 事件处理 ============

    def _on_wakeup_detected(self, event) -> None:
        '''
        :brief 处理唤醒词检测事件
        :desc 仅在 IDLE 状态响应，切换到 AWAKENED → LISTENING
        '''
        with self._lock:
            if self._state != STATE_IDLE:
                logger.debug("[StateMachine] 非 IDLE 状态收到唤醒事件，忽略")
                return

            self._set_state(STATE_AWAKENED)

        try:
            from sub.text_to_speech.events import TTSRequestEvent
            self.eventBus.publish(TTSRequestEvent(
                text=self._current_config.get("wakeup_prompt", "我在听"),
                source=self.module_name,
            ))
        except Exception as e:
            self.handle_error(e, fatal=False)

        with self._lock:
            self._set_state(STATE_LISTENING)

        logger.info("[Interaction] 唤醒成功，开始监听")

    def _on_voice_result(self, event) -> None:
        '''
        :brief 处理语音识别结果
        :desc 仅在 LISTENING 状态响应，将文本转发给 LLM Agent
        '''
        with self._lock:
            if self._state != STATE_LISTENING:
                logger.debug("[StateMachine] 非 LISTENING 状态收到 ASR 结果，忽略")
                return

            self._cancel_multi_turn_timer()
            self._set_state(STATE_PROCESSING)

        self.stateStore.set(KEY_INTERACTION_LAST_USER_TEXT, event.text)
        logger.info(f"[Interaction] 用户说: {event.text}")

        try:
            from core.pub.event.ai import AgentRequestEvent
            self.eventBus.publish(AgentRequestEvent(
                text=event.text,
                include_vision=self._current_config.get("include_vision", False),
                source=self.module_name,
            ))
        except Exception as e:
            self.handle_error(e, fatal=False)
            self._try_speak_error()
            with self._lock:
                self._set_state(STATE_IDLE)

    def _on_asr_timeout(self, event) -> None:
        '''
        :brief 处理 ASR 超时
        :desc 多轮模式下提示并继续监听，否则告别并回到 IDLE
        '''
        self._handle_asr_failure()

    def _on_no_speech(self, event) -> None:
        '''
        :brief 处理未检测到语音
        :desc 多轮模式下提示并继续监听，否则告别并回到 IDLE
        '''
        self._handle_asr_failure()

    def _on_agent_response(self, event) -> None:
        '''
        :brief 处理 LLM Agent 响应
        :desc LLM agent 已经发布了 TTSRequestEvent，此处仅切换到 RESPONDING
        '''
        with self._lock:
            if self._state != STATE_PROCESSING:
                logger.debug("[StateMachine] 非 PROCESSING 状态收到 Agent 响应，忽略")
                return
            self._set_state(STATE_RESPONDING)

        logger.info("[Interaction] 收到 Agent 响应，等待 TTS 播报完成")

    def _on_tts_end(self, event) -> None:
        '''
        :brief 处理 TTS 播放结束
        :desc 多轮模式下继续监听，否则回到 IDLE
        '''
        with self._lock:
            if self._state != STATE_RESPONDING:
                return

            multi_turn = self._current_config.get("multi_turn_enabled", True)
            if multi_turn:
                self._set_state(STATE_LISTENING)
                self.stateStore.set(KEY_INTERACTION_MULTI_TURN_ACTIVE, True)
                self._start_multi_turn_timer()
                logger.info("[Interaction] 多轮对话继续，等待用户输入")
            else:
                self.stateStore.set(KEY_INTERACTION_MULTI_TURN_ACTIVE, False)
                self._set_state(STATE_IDLE)
                logger.info("[Interaction] 单轮对话结束")

    # ============ 内部方法 ============

    def _handle_asr_failure(self) -> None:
        '''
        :brief 统一处理 ASR 超时和无语音检测
        :desc 在锁内确定提示文本和状态变更，锁外发布 TTS 事件以避免死锁
        '''
        prompt = None
        with self._lock:
            if self._state != STATE_LISTENING:
                return

            multi_turn = self._current_config.get("multi_turn_enabled", True)
            is_multi_turn_active = self.stateStore.get(KEY_INTERACTION_MULTI_TURN_ACTIVE, False)

            if multi_turn and is_multi_turn_active:
                prompt = self._current_config.get("timeout_prompt", "没有听到你说话")
                self._set_state(STATE_RESPONDING)
                logger.info("[Interaction] 多轮对话中 ASR 失败，提示用户")
            else:
                prompt = self._current_config.get("goodbye_prompt", "好的，有需要再叫我")
                self.stateStore.set(KEY_INTERACTION_MULTI_TURN_ACTIVE, False)
                self._set_state(STATE_IDLE)
                logger.info("[Interaction] ASR 失败，结束对话")

        if prompt:
            try:
                from sub.text_to_speech.events import TTSRequestEvent
                self.eventBus.publish(TTSRequestEvent(
                    text=prompt,
                    source=self.module_name,
                ))
            except Exception as e:
                self.handle_error(e, fatal=False)

    def _try_speak_error(self) -> None:
        '''
        :brief 尝试播报错误提示
        '''
        try:
            from sub.text_to_speech.events import TTSRequestEvent
            self.eventBus.publish(TTSRequestEvent(
                text=self._current_config.get("error_prompt", "出了点问题，请再试一次"),
                source=self.module_name,
            ))
        except Exception as e:
            self.handle_error(e, fatal=False)

    def _set_state(self, new_state: str) -> None:
        '''
        :brief 设置状态并发布状态变化事件
        :param new_state: 新状态
        :attention 调用者必须持有 self._lock
        '''
        old_state = self._state
        if old_state == new_state:
            return

        self._state = new_state
        self.stateStore.set(KEY_INTERACTION_STATE, new_state)

        logger.debug(f"[StateMachine] {old_state} → {new_state}")
        self.eventBus.publish(InteractionStateChangeEvent(
            old_state=old_state,
            new_state=new_state,
            source=self.module_name,
        ))

    def _start_multi_turn_timer(self) -> None:
        '''
        :brief 启动多轮对话超时计时器
        :attention 调用者必须持有 self._lock
        '''
        self._cancel_multi_turn_timer()
        timeout = self._current_config.get("multi_turn_timeout", 15.0)
        self._multi_turn_timer = threading.Timer(timeout, self._on_multi_turn_timeout)
        self._multi_turn_timer.daemon = True
        self._multi_turn_timer.start()

    def _cancel_multi_turn_timer(self) -> None:
        '''
        :brief 取消多轮对话超时计时器
        :attention 调用者必须持有 self._lock
        '''
        if self._multi_turn_timer is not None:
            self._multi_turn_timer.cancel()
            self._multi_turn_timer = None

    def _on_multi_turn_timeout(self) -> None:
        '''
        :brief 多轮对话超时回调
        :desc 超时后回到 IDLE 状态，播报告别语。
              由 Timer 线程调用，需获取锁并检查状态防止竞态。
        '''
        with self._lock:
            # 定时器触发前状态可能已被其他线程改变，需重新检查
            if self._state != STATE_LISTENING:
                return

            self._multi_turn_timer = None
            self.stateStore.set(KEY_INTERACTION_MULTI_TURN_ACTIVE, False)
            self._set_state(STATE_IDLE)

        logger.info("[Interaction] 多轮对话超时，结束对话")

        try:
            from sub.text_to_speech.events import TTSRequestEvent
            self.eventBus.publish(TTSRequestEvent(
                text=self._current_config.get("goodbye_prompt", "好的，有需要再叫我"),
                source=self.module_name,
            ))
        except Exception as e:
            self.handle_error(e, fatal=False)
