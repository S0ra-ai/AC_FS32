"""
:brief LLM Agent 子模块
:desc
    集成大语言模型实现语音控制机器人交互。
    通过 llm_service 获取 Provider，使用 PromptManager 动态组装提示词，
    通过 SemanticRequestEvent 接入语义规划/PlanExecutor；旧 ActionDispatcher 仅作为显式兼容路径。

    支持功能：
    - 纯文本对话
    - 视觉多模态对话（携带摄像头帧）
    - 配置驱动的动作分发（action_registry）
    - 对话历史管理（可配置轮次上限）
    - RAG 知识注入
    - 意图分类（question/command/calibration/config）
    - 前置条件检查与动作结果反馈

:author AI
:date 2025/07/15
:version 2.2.2
:history
    2.2.2 - 2026/03/21
        :brief shutdown()视频通道取消订阅增加try/except防止异常泄漏
    2.2.1 - 2026/03/21
        :brief 统一日志为 Logger.get_logger
    2.2.0 - 2026/03/19
        :brief 新增混合语义理解：关键词匹配(Level 1) + LLM(Level 2)
    2.1.0 - 2025/07/15
        :brief 新增意图分类、need_confirm/need_vision、ActionResultEvent 支持
    2.0.0 - 2025/07/15
        :brief 重构：Provider 管理移交 llm_service，提示词模板化，动作注册表配置化
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import base64
import json
import threading
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from core.init.submod import SubModule
from core.pub.event.semantic import SemanticRequestEvent
from sub.logger import Logger
from core.pub.event.ai import AgentRequestEvent, AgentResponseEvent
from sub.text_to_speech.events import TTSRequestEvent
from sub.llm_service.events import LLMServiceReadyEvent

from .events import LLMConversationClearEvent
from .states import (
    KEY_LLM_AGENT_READY,
    KEY_LLM_AGENT_MODEL,
    KEY_LLM_AGENT_VLLM_MODEL,
    KEY_LLM_AGENT_HISTORY_LENGTH,
    KEY_LLM_AGENT_VISION_ENABLED,
    KEY_LLM_AGENT_LAST_SUCCESS,
    KEY_LLM_AGENT_BUSY,
)
from .action_dispatcher import ActionDispatcher, ActionRegistry
from .keyword_matcher import KeywordMatcher, MatchResult

if TYPE_CHECKING:
    import numpy as np
    from sub.llm_service.providers.base import LLMProvider

logger = Logger.get_logger("LLMAgent")


class LLMAgent(SubModule):
    """
    :brief LLM Agent 子模块
    :desc 对话管理、动作分发（Provider 由 llm_service 管理）
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "llm_agent"

        self._dispatcher: Optional[ActionDispatcher] = None
        self._action_registry: Optional[ActionRegistry] = None
        self._keyword_matcher: Optional[KeywordMatcher] = None
        self._history: List[Dict[str, str]] = []
        self._history_lock = threading.Lock()
        self._max_history: int = 20
        self._system_prompt: str = ""
        self._enable_vision: bool = False
        self._semantic_pipeline_enabled: bool = True
        self._legacy_direct_dispatch_enabled: bool = False
        self._video_channel = None
        self._frame_data_id = "llm_agent.latest_frame"
        self._processing_lock = threading.Lock()

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化 LLM Agent 模块
        """
        try:
            config = self._load_config("llm_agent", kwargs)

            self._max_history = config.get("max_history", 20)
            self._enable_vision = config.get("enable_vision", False)
            semantic_config = config.get("semantic_pipeline", {})
            self._semantic_pipeline_enabled = semantic_config.get("enabled", True)
            self._legacy_direct_dispatch_enabled = semantic_config.get("legacy_direct_dispatch_enabled", False)

            # 1. 初始化动作注册表（从配置加载）
            registry_config = config.get("action_registry", {})
            self._action_registry = ActionRegistry(registry_config)
            self._dispatcher = ActionDispatcher(
                self.eventBus,
                self._action_registry,
                self.module_name,
                state_store=self.stateStore,
            )

            # 1.5 初始化关键词匹配引擎（零开销本地匹配）
            self._keyword_matcher = KeywordMatcher(registry_config)

            # 2. 构建系统提示词（从 llm_service 的 PromptManager）
            self._system_prompt = self._build_system_prompt(config)

            # 3. 检查 llm_service 是否就绪
            provider = self.stateStore.get("llm_service.provider")
            provider_ready = provider is not None

            # 4. 获取视频流通道（视觉模式）
            if self._enable_vision and self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")
                if self._video_channel:
                    self._video_channel.subscribe(self._on_video_frame)
                    logger.info("[LLMAgent] 已订阅视频流")

            # 5. 初始化状态
            self._history.clear()
            self.stateStore.set(KEY_LLM_AGENT_READY, provider_ready)
            self.stateStore.set(KEY_LLM_AGENT_HISTORY_LENGTH, 0)
            self.stateStore.set(KEY_LLM_AGENT_VISION_ENABLED, self._enable_vision)
            self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, True)
            self.stateStore.set(KEY_LLM_AGENT_BUSY, False)

            if provider_ready:
                model_info = provider.get_model_info()
                self.stateStore.set(KEY_LLM_AGENT_MODEL, model_info.get("default", ""))
                self.stateStore.set(KEY_LLM_AGENT_VLLM_MODEL, model_info.get("vision", ""))

            # 6. 订阅事件
            self.subscribe_events()

            self._initialized = True
            logger.info(f"[LLMAgent] 初始化完成 provider_ready={provider_ready}")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")

    def shutdown(self) -> None:
        """
        :brief 关闭 LLM Agent 模块
        """
        self.unsubscribe_events()

        if self._video_channel:
            try:
                self._video_channel.unsubscribe(self._on_video_frame)
            except Exception as e:
                self.logger.warning(f"[Shutdown] 视频通道取消订阅失败: {e}")
            self._video_channel = None

        with self._history_lock:
            self._history.clear()

        if self.dataBuffer.exists(self._frame_data_id):
            self.dataBuffer.release(self._frame_data_id)

        self.stateStore.set(KEY_LLM_AGENT_READY, False)
        self.stateStore.set(KEY_LLM_AGENT_BUSY, False)

        self._initialized = False
        logger.info("[LLMAgent] 已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(AgentRequestEvent, self._on_agent_request)
        self.eventBus.subscribe(LLMConversationClearEvent, self._on_clear_history)
        self.eventBus.subscribe(LLMServiceReadyEvent, self._on_llm_service_ready)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(AgentRequestEvent, self._on_agent_request)
        self.eventBus.unsubscribe(LLMConversationClearEvent, self._on_clear_history)
        self.eventBus.unsubscribe(LLMServiceReadyEvent, self._on_llm_service_ready)

    # ============ 事件处理 ============

    def _on_llm_service_ready(self, event: LLMServiceReadyEvent) -> None:
        """
        :brief LLM Service 就绪/切换时更新状态
        """
        self.stateStore.set(KEY_LLM_AGENT_READY, True)
        try:
            model_info = json.loads(event.model_info) if event.model_info else {}
            self.stateStore.set(KEY_LLM_AGENT_MODEL, model_info.get("default", ""))
            self.stateStore.set(KEY_LLM_AGENT_VLLM_MODEL, model_info.get("vision", ""))
        except json.JSONDecodeError:
            pass
        logger.info(f"[LLMAgent] LLM Service 就绪: provider={event.provider_name}")

    def _on_agent_request(self, event: AgentRequestEvent) -> None:
        """
        :brief 处理 Agent 请求事件（混合语义理解）
        :desc 三级语义理解策略：
              Level 1: 关键词匹配（零开销，覆盖90%日常指令）
              Level 2: LLM 理解（需 Provider 就绪）
        :param event: AgentRequestEvent
        """
        if not self._initialized:
            return

        text = event.text.strip()
        if not text:
            return

        if not self._processing_lock.acquire(blocking=False):
            logger.warning("[LLMAgent] 上一个请求仍在处理中，跳过")
            return

        try:
            self.stateStore.set(KEY_LLM_AGENT_BUSY, True)
            logger.info(f"[LLMAgent] 收到请求: {text[:50]}...")

            # ── Level 1: 关键词匹配（零延迟）──
            if self._keyword_matcher:
                match_result = self._keyword_matcher.match(text)
                if match_result and match_result.confidence >= 0.7:
                    logger.info(
                        f"[LLMAgent] 关键词匹配命中: {match_result.action_id} "
                        f"confidence={match_result.confidence} type={match_result.match_type}"
                    )
                    self._emit_parsing_result(
                        text, match_result.action_id, {"confidence": match_result.confidence}, "keyword"
                    )
                    self._handle_keyword_match(match_result, text)
                    return

            # ── Level 2: LLM 理解 ──
            self._handle_llm_request(text, event.include_vision)

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
            self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, False)
        finally:
            self.stateStore.set(KEY_LLM_AGENT_BUSY, False)
            self._processing_lock.release()

    def _handle_keyword_match(self, match_result: MatchResult, text: str) -> None:
        """
        :brief 处理关键词匹配结果
        :desc 直接通过 ActionDispatcher 分发，跳过 LLM 调用
        :param match_result: 关键词匹配结果
        :param text: 原始用户输入
        """
        action_id = match_result.action_id
        action_def = self._action_registry.get_action(action_id) if self._action_registry else None

        if not action_def:
            if self._semantic_pipeline_enabled:
                self._submit_semantic_request(text, "llm_agent.keyword", {})
            else:
                logger.warning(f"[LLMAgent] 关键词匹配的动作 '{action_id}' 在注册表中未找到")
            return

        # 构建动作字符串用于分发
        if match_result.params:
            param_values = list(match_result.params.values())
            if "colors" in match_result.params:
                # RGB 特殊处理
                colors = match_result.params["colors"]
                action_str = "rgb_control"
            else:
                args = ",".join(f"'{v}'" for v in param_values)
                action_str = f"{action_id}({args})"
        else:
            action_str = action_id

        if self._semantic_pipeline_enabled and not self._legacy_direct_dispatch_enabled:
            self._submit_semantic_request(
                text,
                "llm_agent.keyword",
                {"legacy_action": action_str, "keyword_action_id": action_id},
                response_hint=f"已提交计划预览：{action_def.get('description', action_id)}",
            )
            self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, True)
            return

        if not self._dispatcher:
            logger.warning("[LLMAgent] legacy ActionDispatcher 不可用")
            return

        # 兼容路径：只在 semantic_pipeline.legacy_direct_dispatch_enabled=true 时直接分发
        dispatch_results = self._dispatcher.dispatch([action_str])

        # 生成简单反馈（无需 LLM）
        desc = action_def.get("description", action_id)
        if dispatch_results and dispatch_results[0]:
            response_text = f"好的，{desc}"
        else:
            response_text = f"执行失败：{desc}"

        # 发布响应事件
        self.eventBus.publish(
            AgentResponseEvent(
                source=self.module_name,
                response_text=response_text,
                actions=[action_str],
                intent="command",
            )
        )

        # TTS 播报
        self.eventBus.publish(
            TTSRequestEvent(
                source=self.module_name,
                text=response_text,
            )
        )

        self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, True)

    def _handle_llm_request(self, text: str, include_vision: bool = False) -> None:
        """
        :brief 通过 LLM 处理请求（Level 2）
        :param text: 用户输入文本
        :param include_vision: 是否携带视觉帧
        """
        # 1. 构建消息列表
        messages = self._build_messages(text)

        # 2. 获取视觉帧（如需要）
        image_b64 = None
        if include_vision and self._enable_vision:
            image_b64 = self._capture_frame_b64()
            if image_b64 is None:
                logger.debug("[LLMAgent] 视觉模式已启用但未捕获到帧")

        # 3. 调用 LLM（通过 llm_service provider）
        result = self._call_llm(messages, image_b64)

        if result:
            response_text = result.get("response", "")
            actions = result.get("action", [])
            intent = result.get("intent", "command" if actions else "question")
            need_confirm = result.get("need_confirm", False)
            need_vision = result.get("need_vision", False)

            # 发布命令解析结果事件（用于仿真面板可视化）
            self._emit_parsing_result(text, intent, {"actions": actions}, "llm")

            # 4. 发布 AgentResponseEvent
            self.eventBus.publish(
                AgentResponseEvent(
                    source=self.module_name,
                    response_text=response_text,
                    actions=actions,
                    intent=intent,
                    need_confirm=need_confirm,
                    need_vision=need_vision,
                )
            )

            # 5. 提交语义规划；旧 direct dispatch 仅作为显式兼容路径
            if actions:
                if self._semantic_pipeline_enabled and not self._legacy_direct_dispatch_enabled:
                    self._submit_semantic_request(
                        text,
                        "llm_agent.llm",
                        {"llm_actions": actions, "llm_response": response_text},
                        publish_response=False,
                    )
                    logger.info("[LLMAgent] LLM 动作已提交语义规划: %s", actions)
                elif self._dispatcher:
                    dispatch_results = self._dispatcher.dispatch(actions)
                    logger.info(f"[LLMAgent] legacy 动作分发结果: {dispatch_results}")

            # 6. TTS 播报
            if response_text:
                self.eventBus.publish(
                    TTSRequestEvent(
                        source=self.module_name,
                        text=response_text,
                    )
                )

            # 7. 更新对话历史
            self._add_to_history("user", text)
            self._add_to_history("assistant", response_text)

            self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, True)
        else:
            logger.warning("[LLMAgent] LLM 返回空结果")
            self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, False)

    def _on_clear_history(self, event: LLMConversationClearEvent) -> None:
        """
        :brief 清除对话历史
        """
        with self._history_lock:
            self._history.clear()
        self.stateStore.set(KEY_LLM_AGENT_HISTORY_LENGTH, 0)
        logger.info("[LLMAgent] 对话历史已清除")

    def _submit_semantic_request(
        self,
        text: str,
        entrypoint: str,
        context: Dict[str, Any],
        response_hint: str = "已提交语义规划，等待计划确认或执行结果",
        publish_response: bool = True,
    ) -> None:
        """
        :brief 提交语义规划请求，避免 llm_agent 直接执行硬件动作
        """
        self.eventBus.publish(
            SemanticRequestEvent(
                source=self.module_name,
                text=text,
                entrypoint=entrypoint,
                context=context,
            )
        )
        if publish_response:
            self.eventBus.publish(
                AgentResponseEvent(
                    source=self.module_name,
                    response_text=response_hint,
                    actions=[context.get("legacy_action")] if context.get("legacy_action") else [],
                    intent="command",
                    need_confirm=True,
                )
            )
            self.eventBus.publish(
                TTSRequestEvent(
                    source=self.module_name,
                    text=response_hint,
                )
            )

    def _emit_parsing_result(self, raw_text: str, intent: str, params: dict, method: str) -> None:
        """
        :brief 发布命令解析结果事件（用于仿真面板可视化）
        """
        try:
            from core.pub.event.simulation import CommandParsingResultEvent

            self.eventBus.publish(
                CommandParsingResultEvent(
                    source=self.module_name,
                    raw_text=raw_text,
                    parsed_intent=intent,
                    parsed_params=params,
                    confidence=params.get("confidence", 0.0),
                    method=method,
                )
            )
        except Exception:
            pass  # 仿真事件非关键路径

    # ============ 视频流处理 ============

    def _on_video_frame(self, frame: "np.ndarray") -> None:
        """
        :brief 接收视频帧，保留最新一帧到 DataBuffer
        """
        if self.dataBuffer.exists(self._frame_data_id):
            self.dataBuffer.release(self._frame_data_id)
        self.dataBuffer.put(self._frame_data_id, frame, metadata={"source": self.module_name, "format": "numpy"})

    def _capture_frame_b64(self) -> Optional[str]:
        """
        :brief 捕获最新帧并编码为 base64
        """
        frame = self.dataBuffer.get(self._frame_data_id) if self.dataBuffer.exists(self._frame_data_id) else None

        if frame is None:
            logger.debug("[LLMAgent] 无可用视频帧")
            return None

        try:
            import cv2

            _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            return base64.b64encode(buffer).decode("utf-8")
        except ImportError:
            logger.warning("[LLMAgent] cv2 未安装，无法编码帧")
            return None
        except Exception as e:
            logger.error(f"[LLMAgent] 帧编码失败: {e}")
            return None

    # ============ LLM 调用 ============

    def _build_system_prompt(self, config: Dict) -> str:
        """
        :brief 构建系统提示词
        :desc 优先使用 PromptManager 模板，fallback 到 config 中的 system_prompt
        """
        prompt_mgr = self.stateStore.get("llm_service.prompt_manager")
        knowledge_base = self.stateStore.get("llm_service.knowledge_base")

        # 构建动作库描述
        actions_text = ""
        if self._action_registry:
            actions_text = self._action_registry.build_action_prompt()

        # 构建平台信息
        platform_map = {0: "测试平台", 1: "智能小车", 2: "四足机器人"}
        platform_text = platform_map.get(self.get_effective_platform(), "未知")

        # 构建知识上下文
        knowledge_text = ""
        try:
            if knowledge_base:
                knowledge_base.load_documents()
        except Exception as e:
            logger.warning(f"[LLMAgent] 知识库加载失败: {e}")

        context = {
            "actions": actions_text or self._default_actions_text(),
            "platform": platform_text,
            "knowledge": "",
        }

        # 尝试从模板构建
        if prompt_mgr:
            prompt = prompt_mgr.build_system_prompt("robot_assistant", context)
            if prompt:
                return prompt

        # Fallback: config 中的 system_prompt
        return config.get("system_prompt", "你是一个智能小车机器人助手。")

    @staticmethod
    def _default_actions_text() -> str:
        """
        :brief 默认动作库文本（当 action_registry 为空时）
        """
        return """- 红灯：(255,0,0)
- 绿灯：(0,255,0)
- 蓝灯：(0,0,255)
- 关灯：(0,0,0)
- 追踪颜色色块：object_tracking('颜色名')
- 巡线：line_following('颜色名')
- 跟随人员：follow_person()
- 停止跟随：stop_follow
- 停止：stop
- 前进：forward
- 后退：backward
- 左转：turn_left
- 右转：turn_right
- 停止追踪：stop_tracking"""

    def _build_messages(self, user_text: str) -> List[Dict[str, str]]:
        """
        :brief 构建 LLM 消息列表
        :param user_text: 用户输入文本
        :return: OpenAI 格式消息列表
        """
        # RAG 知识注入
        knowledge_base = self.stateStore.get("llm_service.knowledge_base")
        enriched_prompt = self._system_prompt
        if knowledge_base:
            context = knowledge_base.get_context(user_text)
            if context:
                enriched_prompt = self._system_prompt + "\n\n" + context

        messages = [{"role": "system", "content": enriched_prompt}]

        with self._history_lock:
            messages.extend(list(self._history))

        messages.append({"role": "user", "content": user_text})
        return messages

    def _call_llm(
        self,
        messages: List[Dict],
        image_b64: Optional[str] = None,
    ) -> Optional[Dict]:
        """
        :brief 通过 llm_service provider 调用 LLM
        """
        provider = self.stateStore.get("llm_service.provider")
        if provider is None:
            logger.error("[LLMAgent] LLM Provider 不可用（llm_service 未就绪）")
            return None

        try:
            raw_response = provider.chat(messages, image_b64)
        except Exception as e:
            logger.error(f"[LLMAgent] LLM 调用失败: {e}")
            return None
        if not raw_response:
            return None

        return self._parse_llm_response(raw_response)

    def _parse_llm_response(self, raw: str) -> Optional[Dict]:
        """
        :brief 解析 LLM 响应为结构化字典
        :desc 支持 JSON 和 Markdown 代码块包裹的 JSON。
              提取 intent/need_confirm/need_vision 字段，兼容旧格式。
        """
        text = raw.strip()

        # 移除 Markdown 代码块
        if text.startswith("```"):
            lines = text.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines).strip()

        # 尝试提取 JSON 对象
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            json_str = text[start : end + 1]
            try:
                result = json.loads(json_str)
                if isinstance(result, dict):
                    action = result.get("action", [])
                    if isinstance(action, str):
                        action = [action]
                    if not isinstance(action, list):
                        action = []
                    response = result.get("response", "")
                    # 兼容旧格式：无 intent 时从 action 推断
                    intent = result.get("intent", "command" if action else "question")
                    need_confirm = bool(result.get("need_confirm", False))
                    need_vision = bool(result.get("need_vision", False))
                    return {
                        "action": action,
                        "response": str(response),
                        "intent": intent,
                        "need_confirm": need_confirm,
                        "need_vision": need_vision,
                    }
            except json.JSONDecodeError:
                logger.warning(f"[LLMAgent] JSON 解析失败: {json_str[:100]}")

        logger.debug("[LLMAgent] 未找到 JSON，使用纯文本响应")
        return {"action": [], "response": text[:200], "intent": "question", "need_confirm": False, "need_vision": False}

    # ============ 对话历史 ============

    def _add_to_history(self, role: str, content: str) -> None:
        """
        :brief 添加消息到对话历史
        """
        if not content:
            return

        with self._history_lock:
            self._history.append({"role": role, "content": content})
            while len(self._history) > self._max_history * 2:
                self._history.pop(0)

        self.stateStore.set(KEY_LLM_AGENT_HISTORY_LENGTH, len(self._history) // 2)
