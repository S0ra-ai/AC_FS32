"""
:brief 交互管理器子模块
:desc 编排语音交互流水线：唤醒词 → TTS提示 → ASR → LLM → 动作 → TTS反馈。
      使用状态机管理交互生命周期，支持多轮对话。
      支持动作执行结果反馈（ActionResultEvent）。

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2025/07/15
        :brief 新增 ActionResultEvent 订阅，动作失败时 TTS 告警
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

import threading
from typing import Any, Dict, Optional

from core.init.submod import SubModule
from sub.logger import Logger

from sub.interaction_manager.events import InteractionStateChangeEvent
from sub.interaction_manager.states import (
    KEY_INTERACTION_STATE,
    KEY_INTERACTION_MULTI_TURN_ACTIVE,
    KEY_INTERACTION_LAST_USER_TEXT,
    KEY_INTERACTION_CONFIRM_ID,
    STATE_IDLE,
    STATE_AWAKENED,
    STATE_LISTENING,
    STATE_PROCESSING,
    STATE_RESPONDING,
    STATE_CONFIRMING,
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
    "confirm_positive_keywords": [
        "是",
        "好",
        "好的",
        "对",
        "嗯",
        "可以",
        "行",
        "没问题",
        "确认",
        "跟随",
        "开始",
        "继续",
    ],
    "confirm_negative_keywords": [
        "不",
        "不要",
        "不是",
        "算了",
        "取消",
        "停",
        "别",
        "不用",
        "不了",
        "停止",
    ],
    "confirm_timeout": 10.0,
    "processing_timeout": 30.0,
}


class InteractionManager(SubModule):
    """
    :brief 交互管理器
    :desc 管理语音交互状态机，编排唤醒、ASR、LLM、TTS 之间的流转
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "interaction_manager"

        self._state: str = STATE_IDLE
        self._lock = threading.Lock()
        self._multi_turn_timer: Optional[threading.Timer] = None
        self._current_config: Dict[str, Any] = dict(_DEFAULTS)

        # PROCESSING 超时（LLM 无响应保护）
        self._processing_timer: Optional[threading.Timer] = None

        # 语音确认相关
        self._confirm_id: Optional[str] = None
        self._confirm_timeout_timer: Optional[threading.Timer] = None
        self._confirm_previous_state: Optional[str] = None

    # ============ 生命周期 ============

    def initialize(self, **kwargs: Any) -> None:
        """
        :brief 初始化交互管理器
        :desc 加载配置、设置初始状态、订阅事件
        """
        config = self._load_config("interaction_manager", overrides=kwargs, defaults=_DEFAULTS)
        self._current_config = config

        self._state = STATE_IDLE
        self.stateStore.set(KEY_INTERACTION_STATE, STATE_IDLE)
        self.stateStore.set(KEY_INTERACTION_MULTI_TURN_ACTIVE, False)
        self.stateStore.set(KEY_INTERACTION_LAST_USER_TEXT, "")
        self.stateStore.set(KEY_INTERACTION_CONFIRM_ID, "")

        self.subscribe_events()
        self._initialized = True
        logger.info("[Interaction] 交互管理器初始化完成")

    def shutdown(self) -> None:
        """
        :brief 关闭交互管理器
        """
        with self._lock:
            self._cancel_multi_turn_timer()
            self._cancel_confirm_timer()
            self._cancel_processing_timer()
        self.unsubscribe_events()
        self._initialized = False
        logger.info("[Interaction] 交互管理器已关闭")

    def restart(self, **kwargs: Any) -> None:
        """
        :brief 重启交互管理器
        """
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
        from core.pub.event.ai import AgentResponseEvent, ActionResultEvent
        from sub.text_to_speech.events import TTSSpeakEndEvent
        from core.pub.event.interaction import VoiceConfirmRequestEvent

        self.eventBus.subscribe(WakeupDetectedEvent, self._on_wakeup_detected)
        self.eventBus.subscribe(VoiceRecognitionResultEvent, self._on_voice_result)
        self.eventBus.subscribe(ASRTimeoutEvent, self._on_asr_timeout)
        self.eventBus.subscribe(ASRNoSpeechDetectedEvent, self._on_no_speech)
        self.eventBus.subscribe(AgentResponseEvent, self._on_agent_response)
        self.eventBus.subscribe(TTSSpeakEndEvent, self._on_tts_end)
        self.eventBus.subscribe(VoiceConfirmRequestEvent, self._on_confirm_request)
        self.eventBus.subscribe(ActionResultEvent, self._on_action_result)

    def unsubscribe_events(self) -> None:
        from sub.wakeup_word.events import WakeupDetectedEvent
        from sub.voice_recognition.events import (
            VoiceRecognitionResultEvent,
            ASRTimeoutEvent,
            ASRNoSpeechDetectedEvent,
        )
        from core.pub.event.ai import AgentResponseEvent, ActionResultEvent
        from sub.text_to_speech.events import TTSSpeakEndEvent
        from core.pub.event.interaction import VoiceConfirmRequestEvent

        self.eventBus.unsubscribe(WakeupDetectedEvent, self._on_wakeup_detected)
        self.eventBus.unsubscribe(VoiceRecognitionResultEvent, self._on_voice_result)
        self.eventBus.unsubscribe(ASRTimeoutEvent, self._on_asr_timeout)
        self.eventBus.unsubscribe(ASRNoSpeechDetectedEvent, self._on_no_speech)
        self.eventBus.unsubscribe(AgentResponseEvent, self._on_agent_response)
        self.eventBus.unsubscribe(TTSSpeakEndEvent, self._on_tts_end)
        self.eventBus.unsubscribe(VoiceConfirmRequestEvent, self._on_confirm_request)
        self.eventBus.unsubscribe(ActionResultEvent, self._on_action_result)

    # ============ 事件处理 ============

    def _on_wakeup_detected(self, event) -> None:
        """
        :brief 处理唤醒词检测事件
        :desc 仅在 IDLE 状态响应，切换到 AWAKENED → LISTENING
        """
        with self._lock:
            if self._state != STATE_IDLE:
                logger.debug("[StateMachine] 非 IDLE 状态收到唤醒事件，忽略")
                return

            self._set_state(STATE_AWAKENED)

        try:
            from sub.text_to_speech.events import TTSRequestEvent

            self.eventBus.publish(
                TTSRequestEvent(
                    text=self._current_config.get("wakeup_prompt", "我在听"),
                    source=self.module_name,
                )
            )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

        with self._lock:
            self._set_state(STATE_LISTENING)

        logger.info("[Interaction] 唤醒成功，开始监听")

    def _on_voice_result(self, event) -> None:
        """
        :brief 处理语音识别结果
        :desc LISTENING 状态下转发给 LLM Agent；
              CONFIRMING 状态下进行关键词匹配判断是否确认
        """
        with self._lock:
            if self._state == STATE_CONFIRMING:
                self._cancel_confirm_timer()
                confirm_id = self._confirm_id
                self._set_state(STATE_IDLE)
                self._confirm_id = None
                self.stateStore.set(KEY_INTERACTION_CONFIRM_ID, "")
            elif self._state == STATE_LISTENING:
                self._cancel_multi_turn_timer()
                self._set_state(STATE_PROCESSING)
                confirm_id = None
            else:
                logger.debug("[StateMachine] 非 LISTENING/CONFIRMING 状态收到 ASR 结果，忽略")
                return

        self.stateStore.set(KEY_INTERACTION_LAST_USER_TEXT, event.text)

        if confirm_id is not None:
            # CONFIRMING 模式：关键词匹配
            confirmed = self._match_confirmation(event.text)
            logger.info(f"[Confirm] 用户回答: '{event.text}' → {'确认' if confirmed else '拒绝'}")

            from core.pub.event.interaction import VoiceConfirmResponseEvent

            self.eventBus.publish(
                VoiceConfirmResponseEvent(
                    source=self.module_name,
                    confirmation_id=confirm_id,
                    confirmed=confirmed,
                    response_text=event.text,
                    timed_out=False,
                )
            )
            return

        # 正常 LISTENING → PROCESSING 流程
        logger.info(f"[Interaction] 用户说: {event.text}")

        # 启动 PROCESSING 超时保护（防止 LLM 无响应导致状态卡死）
        with self._lock:
            self._start_processing_timer()

        try:
            from core.pub.event.ai import AgentRequestEvent

            self.eventBus.publish(
                AgentRequestEvent(
                    text=event.text,
                    include_vision=self._current_config.get("include_vision", False),
                    source=self.module_name,
                )
            )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
            self._try_speak_error()
            with self._lock:
                self._cancel_processing_timer()
                self._set_state(STATE_IDLE)

    def _on_asr_timeout(self, event) -> None:
        """
        :brief 处理 ASR 超时
        :desc CONFIRMING 状态下发布超时响应；正常模式下走 ASR 失败流程
        """
        if self._handle_confirm_timeout_if_needed():
            return
        self._handle_asr_failure()

    def _on_no_speech(self, event) -> None:
        """
        :brief 处理未检测到语音
        :desc CONFIRMING 状态下发布超时响应；正常模式下走 ASR 失败流程
        """
        if self._handle_confirm_timeout_if_needed():
            return
        self._handle_asr_failure()

    def _on_agent_response(self, event) -> None:
        """
        :brief 处理 LLM Agent 响应
        :desc LLM agent 已经发布了 TTSRequestEvent，此处仅切换到 RESPONDING
        """
        with self._lock:
            self._cancel_processing_timer()
            if self._state != STATE_PROCESSING:
                logger.debug("[StateMachine] 非 PROCESSING 状态收到 Agent 响应，忽略")
                return
            self._set_state(STATE_RESPONDING)

        logger.info("[Interaction] 收到 Agent 响应，等待 TTS 播报完成")

    def _on_action_result(self, event) -> None:
        """
        :brief 处理动作执行结果
        :desc 失败时通过 TTS 告警用户，成功时记录日志
        :param event: ActionResultEvent
        """
        if event.success:
            logger.info(f"[Interaction] 动作成功: {event.action_type}")
            return

        logger.warning(f"[Interaction] 动作失败: {event.action_type} - {event.message}")
        try:
            from sub.text_to_speech.events import TTSRequestEvent

            warning_text = event.message if event.message else f"{event.action_type} 执行失败"
            self.eventBus.publish(
                TTSRequestEvent(
                    text=warning_text,
                    source=self.module_name,
                )
            )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _on_tts_end(self, event) -> None:
        """
        :brief 处理 TTS 播放结束
        :desc CONFIRMING 状态下 TTS 播完提示语后无需额外操作（ASR 由唤醒/管线自动触发）；
              RESPONDING 状态下多轮继续监听，否则回到 IDLE。
        """
        with self._lock:
            if self._state == STATE_CONFIRMING:
                # TTS 播完确认提示语，等待 ASR 结果（ASR 已由管线自动触发）
                logger.debug("[Confirm] TTS 播报完成，等待用户语音回答")
                return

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
        """
        :brief 统一处理 ASR 超时和无语音检测
        :desc 在锁内确定提示文本和状态变更，锁外发布 TTS 事件以避免死锁
        """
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

                self.eventBus.publish(
                    TTSRequestEvent(
                        text=prompt,
                        source=self.module_name,
                    )
                )
            except Exception as e:
                self.handle_error(e, fatal=False, error_code="E6002")

    def _try_speak_error(self) -> None:
        """
        :brief 尝试播报错误提示
        """
        try:
            from sub.text_to_speech.events import TTSRequestEvent

            self.eventBus.publish(
                TTSRequestEvent(
                    text=self._current_config.get("error_prompt", "出了点问题，请再试一次"),
                    source=self.module_name,
                )
            )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _set_state(self, new_state: str) -> None:
        """
        :brief 设置状态并发布状态变化事件
        :param new_state: 新状态
        :attention 调用者必须持有 self._lock
        """
        old_state = self._state
        if old_state == new_state:
            return

        self._state = new_state
        self.stateStore.set(KEY_INTERACTION_STATE, new_state)

        logger.debug(f"[StateMachine] {old_state} → {new_state}")
        self.eventBus.publish(
            InteractionStateChangeEvent(
                old_state=old_state,
                new_state=new_state,
                source=self.module_name,
            )
        )

    def _start_multi_turn_timer(self) -> None:
        """
        :brief 启动多轮对话超时计时器
        :attention 调用者必须持有 self._lock
        """
        self._cancel_multi_turn_timer()
        timeout = self._current_config.get("multi_turn_timeout", 15.0)
        self._multi_turn_timer = threading.Timer(timeout, self._on_multi_turn_timeout)
        self._multi_turn_timer.daemon = True
        self._multi_turn_timer.start()

    def _cancel_multi_turn_timer(self) -> None:
        """
        :brief 取消多轮对话超时计时器
        :attention 调用者必须持有 self._lock
        """
        if self._multi_turn_timer is not None:
            self._multi_turn_timer.cancel()
            self._multi_turn_timer = None

    def _on_multi_turn_timeout(self) -> None:
        """
        :brief 多轮对话超时回调
        :desc 超时后回到 IDLE 状态，播报告别语。
              由 Timer 线程调用，需获取锁并检查状态防止竞态。
        """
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

            self.eventBus.publish(
                TTSRequestEvent(
                    text=self._current_config.get("goodbye_prompt", "好的，有需要再叫我"),
                    source=self.module_name,
                )
            )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    # ============ PROCESSING 超时保护 ============

    def _start_processing_timer(self) -> None:
        """
        :brief 启动 PROCESSING 状态超时计时器
        :desc 防止 LLM 无响应（如离线、服务不可用）导致状态机卡死
        :attention 调用者必须持有 self._lock
        """
        self._cancel_processing_timer()
        timeout = self._current_config.get("processing_timeout", 30.0)
        self._processing_timer = threading.Timer(timeout, self._on_processing_timeout)
        self._processing_timer.daemon = True
        self._processing_timer.start()

    def _cancel_processing_timer(self) -> None:
        """
        :brief 取消 PROCESSING 超时计时器
        :attention 调用者必须持有 self._lock
        """
        if self._processing_timer is not None:
            self._processing_timer.cancel()
            self._processing_timer = None

    def _on_processing_timeout(self) -> None:
        """
        :brief PROCESSING 超时回调
        :desc LLM Agent 未在超时时间内响应，回到 IDLE 并播报错误提示。
              由 Timer 线程调用，需获取锁并检查状态防止竞态。
        """
        with self._lock:
            if self._state != STATE_PROCESSING:
                return
            self._processing_timer = None
            self._set_state(STATE_IDLE)

        logger.warning("[Interaction] PROCESSING 超时，LLM 未响应（可能离线）")
        self._try_speak_error()

    # ============ 语音确认 ============

    def _on_confirm_request(self, event) -> None:
        """
        :brief 处理语音确认请求
        :desc 收到 VoiceConfirmRequestEvent 后，中断当前交互（如有），
              进入 CONFIRMING 状态，播报提示语并等待用户语音回答。
        :param event: VoiceConfirmRequestEvent
        """
        with self._lock:
            # 保存当前状态，以便确认完成后恢复（如果需要）
            self._confirm_previous_state = self._state

            # 取消所有活跃的定时器
            self._cancel_multi_turn_timer()
            self._cancel_confirm_timer()

            self._confirm_id = event.confirmation_id
            self.stateStore.set(KEY_INTERACTION_CONFIRM_ID, event.confirmation_id)

            timeout = event.timeout or self._current_config.get("confirm_timeout", 10.0)

            self._set_state(STATE_CONFIRMING)

            # 启动确认超时定时器
            self._confirm_timeout_timer = threading.Timer(timeout, self._on_confirm_timeout)
            self._confirm_timeout_timer.daemon = True
            self._confirm_timeout_timer.start()

        logger.info(f"[Confirm] 收到确认请求 [{event.confirmation_id}]: {event.prompt}")

        # 播报提示语
        try:
            from sub.text_to_speech.events import TTSRequestEvent

            self.eventBus.publish(
                TTSRequestEvent(
                    text=event.prompt,
                    source=self.module_name,
                    priority=8,
                )
            )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
            self._publish_confirm_response(event.confirmation_id, False, "", True)

    def _on_confirm_timeout(self) -> None:
        """
        :brief 确认超时回调
        :desc 用户未在超时时间内回答，发布超时响应
        """
        with self._lock:
            if self._state != STATE_CONFIRMING:
                return

            confirm_id = self._confirm_id
            self._confirm_timeout_timer = None
            self._confirm_id = None
            self.stateStore.set(KEY_INTERACTION_CONFIRM_ID, "")
            self._set_state(STATE_IDLE)

        logger.info(f"[Confirm] 确认超时 [{confirm_id}]")
        self._publish_confirm_response(confirm_id, False, "", True)

    def _handle_confirm_timeout_if_needed(self) -> bool:
        """
        :brief 检查是否在 CONFIRMING 状态下处理 ASR 超时
        :return: True 表示已处理（CONFIRMING 状态），False 表示非 CONFIRMING 状态
        """
        with self._lock:
            if self._state != STATE_CONFIRMING:
                return False

            self._cancel_confirm_timer()
            confirm_id = self._confirm_id
            self._confirm_id = None
            self.stateStore.set(KEY_INTERACTION_CONFIRM_ID, "")
            self._set_state(STATE_IDLE)

        logger.info(f"[Confirm] ASR 超时，确认失败 [{confirm_id}]")
        self._publish_confirm_response(confirm_id, False, "", True)
        return True

    def _match_confirmation(self, text: str) -> bool:
        """
        :brief 关键词匹配判断用户是否确认
        :desc 优先匹配否定词（避免"好的不要"被误判为肯定），
              然后匹配肯定词。都不匹配则默认否定。
        :param text: 用户语音识别文本
        :return: True 表示肯定，False 表示否定
        """
        text = text.strip()
        if not text:
            return False

        negative_keywords = self._current_config.get("confirm_negative_keywords", [])
        positive_keywords = self._current_config.get("confirm_positive_keywords", [])

        # 优先检查否定词
        for keyword in negative_keywords:
            if keyword in text:
                return False

        # 检查肯定词
        for keyword in positive_keywords:
            if keyword in text:
                return True

        # 默认否定
        return False

    def _publish_confirm_response(self, confirm_id: str, confirmed: bool, text: str, timed_out: bool) -> None:
        """
        :brief 发布语音确认响应事件
        """
        try:
            from core.pub.event.interaction import VoiceConfirmResponseEvent

            self.eventBus.publish(
                VoiceConfirmResponseEvent(
                    source=self.module_name,
                    confirmation_id=confirm_id,
                    confirmed=confirmed,
                    response_text=text,
                    timed_out=timed_out,
                )
            )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _cancel_confirm_timer(self) -> None:
        """
        :brief 取消确认超时定时器
        :attention 调用者必须持有 self._lock
        """
        if self._confirm_timeout_timer is not None:
            self._confirm_timeout_timer.cancel()
            self._confirm_timeout_timer = None
