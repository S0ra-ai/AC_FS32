'''
:brief LLM Agent 子模块
:desc
    集成大语言模型（阿里云 DashScope / OpenAI 兼容接口）实现语音控制机器人交互。
    订阅 AgentRequestEvent 接收用户指令，调用 LLM 生成结构化响应，
    通过 ActionDispatcher 将动作映射为系统事件，并通过 TTS 播报回复。

    支持功能：
    - 纯文本对话（qwen-max 等）
    - 视觉多模态对话（qwen-vl-max，携带摄像头帧）
    - 动作分发：颜色追踪、巡线、RGB 灯、底盘运动
    - 对话历史管理（可配置轮次上限）

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

import base64
import json
import logging
import threading
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from core.init.submod import SubModule
from core.pub.event.ai import AgentRequestEvent, AgentResponseEvent
from sub.text_to_speech.events import TTSRequestEvent

from .events import LLMConversationClearEvent, LLMModelSwitchEvent
from .states import (
    KEY_LLM_AGENT_READY,
    KEY_LLM_AGENT_MODEL,
    KEY_LLM_AGENT_VLLM_MODEL,
    KEY_LLM_AGENT_HISTORY_LENGTH,
    KEY_LLM_AGENT_VISION_ENABLED,
    KEY_LLM_AGENT_LAST_SUCCESS,
    KEY_LLM_AGENT_BUSY,
)
from .action_dispatcher import ActionDispatcher
from .providers.base import LLMProvider
from .providers.aliyun_provider import AliyunLLMProvider

if TYPE_CHECKING:
    import numpy as np

logger = logging.getLogger(__name__)

# 默认系统提示词
_DEFAULT_SYSTEM_PROMPT = '''# 角色
你是一个智能小车机器人助手。你可以控制小车移动、追踪颜色物体、巡线、控制灯光等。

## 要求与限制
1. 根据用户输入的内容，在动作函数库中找到对应的指令，并输出对应的指令。
2. 为动作序列编织一句精炼（10至30字）、风趣的反馈信息。
3. 直接输出 JSON 结果，不要分析，不要输出多余内容。
4. 格式：{"action":["xx"], "response":"xx"}

## 结构要求
- "action" 键承载按执行顺序排列的函数名称字符串数组，当找不到对应动作时 action 输出 []。
- "response" 键配以简短回复。

## 动作函数库
- 红灯：(255,0,0)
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
- 停止追踪：stop_tracking

### 示例
输入: 追踪红色的色块
输出: {"action":["object_tracking('red')"], "response":"锁定红色目标，轻松追踪！"}
输入: 亮红灯
输出: {"action":["(255,0,0)"], "response":"红灯亮起！"}
输入: 沿着黑线前行
输出: {"action":["line_following('black')"], "response":"沿着黑线前行，一路无阻!"}
输入: 跟着我
输出: {"action":["follow_person()"], "response":"好的，我来跟着你！"}
输入: 不要跟了
输出: {"action":["stop_follow"], "response":"好的，已停止跟随。"}
输入: 你好
输出: {"action":[], "response":"你好呀！有什么我可以帮你的吗？"}
'''


class LLMAgent(SubModule):
    '''
    :brief LLM Agent 子模块
    :desc 集成大语言模型实现语音控制机器人交互
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "llm_agent"

        self._provider: Optional[LLMProvider] = None
        self._dispatcher: Optional[ActionDispatcher] = None
        self._history: List[Dict[str, str]] = []
        self._history_lock = threading.Lock()
        self._max_history: int = 20
        self._system_prompt: str = _DEFAULT_SYSTEM_PROMPT
        self._enable_vision: bool = False
        self._video_channel = None
        self._latest_frame: Optional["np.ndarray"] = None
        self._frame_lock = threading.Lock()
        self._processing_lock = threading.Lock()

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化 LLM Agent 模块
        '''
        try:
            # 1. 加载模块配置
            config = self._load_config("llm_agent", kwargs)

            self._max_history = config.get("max_history", 20)
            self._system_prompt = config.get("system_prompt", _DEFAULT_SYSTEM_PROMPT)
            self._enable_vision = config.get("enable_vision", False)

            # 2. 加载云 API 配置
            provider_name = config.get("provider", "aliyun")
            provider_config = self._build_provider_config(config, provider_name)

            # 3. 初始化 LLM 提供商
            self._provider = self._create_provider(provider_name, provider_config)
            provider_ready = False
            if self._provider:
                provider_ready = self._provider.initialize()

            if not provider_ready:
                logger.warning("[LLMAgent] LLM 提供商初始化失败，模块以降级模式运行")

            # 4. 初始化动作分发器
            self._dispatcher = ActionDispatcher(self.eventBus, self.module_name)

            # 5. 获取视频流通道（视觉模式）
            if self._enable_vision and self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")
                if self._video_channel:
                    self._video_channel.subscribe(self._on_video_frame)
                    logger.info("[LLMAgent] 已订阅视频流")

            # 6. 初始化状态
            self._history.clear()
            self.stateStore.set(KEY_LLM_AGENT_READY, provider_ready)
            self.stateStore.set(KEY_LLM_AGENT_MODEL, provider_config.get("llm_model", ""))
            self.stateStore.set(KEY_LLM_AGENT_VLLM_MODEL, provider_config.get("vllm_model", ""))
            self.stateStore.set(KEY_LLM_AGENT_HISTORY_LENGTH, 0)
            self.stateStore.set(KEY_LLM_AGENT_VISION_ENABLED, self._enable_vision)
            self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, True)
            self.stateStore.set(KEY_LLM_AGENT_BUSY, False)

            # 7. 订阅事件
            self.subscribe_events()

            self._initialized = True
            logger.info("[LLMAgent] 初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True)

    def shutdown(self) -> None:
        '''
        :brief 关闭 LLM Agent 模块
        '''
        self.unsubscribe_events()

        # 取消视频流订阅
        if self._video_channel:
            self._video_channel.unsubscribe(self._on_video_frame)
            self._video_channel = None

        # 关闭提供商
        if self._provider:
            self._provider.shutdown()
            self._provider = None

        # 清理状态
        with self._history_lock:
            self._history.clear()
        self._latest_frame = None

        self.stateStore.set(KEY_LLM_AGENT_READY, False)
        self.stateStore.set(KEY_LLM_AGENT_BUSY, False)

        self._initialized = False
        logger.info("[LLMAgent] 已关闭")

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启模块
        '''
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(AgentRequestEvent, self._on_agent_request)
        self.eventBus.subscribe(LLMConversationClearEvent, self._on_clear_history)
        self.eventBus.subscribe(LLMModelSwitchEvent, self._on_model_switch)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(AgentRequestEvent, self._on_agent_request)
        self.eventBus.unsubscribe(LLMConversationClearEvent, self._on_clear_history)
        self.eventBus.unsubscribe(LLMModelSwitchEvent, self._on_model_switch)

    # ============ 事件处理 ============

    def _on_agent_request(self, event: AgentRequestEvent) -> None:
        '''
        :brief 处理 Agent 请求事件
        :param event: AgentRequestEvent
        '''
        if not self._initialized:
            return

        text = event.text.strip()
        if not text:
            return

        # 防止并发请求
        if not self._processing_lock.acquire(blocking=False):
            logger.warning("[LLMAgent] 上一个请求仍在处理中，跳过")
            return

        try:
            self.stateStore.set(KEY_LLM_AGENT_BUSY, True)
            logger.info(f"[LLMAgent] 收到请求: {text[:50]}...")

            # 1. 构建消息列表
            messages = self._build_messages(text)

            # 2. 获取视觉帧（如需要）
            image_b64 = None
            if event.include_vision and self._enable_vision:
                image_b64 = self._capture_frame_b64()

            # 3. 调用 LLM
            result = self._call_llm(messages, image_b64)

            if result:
                response_text = result.get("response", "")
                actions = result.get("action", [])

                # 4. 发布 AgentResponseEvent
                self.eventBus.publish(AgentResponseEvent(
                    source=self.module_name,
                    response_text=response_text,
                    actions=actions,
                ))

                # 5. 分发动作
                if actions and self._dispatcher:
                    dispatch_results = self._dispatcher.dispatch(actions)
                    logger.info(f"[LLMAgent] 动作分发结果: {dispatch_results}")

                # 6. TTS 播报
                if response_text:
                    self.eventBus.publish(TTSRequestEvent(
                        source=self.module_name,
                        text=response_text,
                    ))

                # 7. 更新对话历史
                self._add_to_history("user", text)
                self._add_to_history("assistant", response_text)

                self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, True)
            else:
                logger.warning("[LLMAgent] LLM 返回空结果")
                self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, False)

        except Exception as e:
            self.handle_error(e, fatal=False)
            self.stateStore.set(KEY_LLM_AGENT_LAST_SUCCESS, False)
        finally:
            self.stateStore.set(KEY_LLM_AGENT_BUSY, False)
            self._processing_lock.release()

    def _on_clear_history(self, event: LLMConversationClearEvent) -> None:
        '''
        :brief 清除对话历史
        '''
        with self._history_lock:
            self._history.clear()
        self.stateStore.set(KEY_LLM_AGENT_HISTORY_LENGTH, 0)
        logger.info("[LLMAgent] 对话历史已清除")

    def _on_model_switch(self, event: LLMModelSwitchEvent) -> None:
        '''
        :brief 切换 LLM 模型
        '''
        if not event.model_name:
            return

        if isinstance(self._provider, AliyunLLMProvider):
            self._provider.set_model(event.model_type, event.model_name)

        if event.model_type == "llm":
            self.stateStore.set(KEY_LLM_AGENT_MODEL, event.model_name)
        elif event.model_type == "vllm":
            self.stateStore.set(KEY_LLM_AGENT_VLLM_MODEL, event.model_name)

        logger.info(f"[LLMAgent] 模型切换: {event.model_type}={event.model_name}")

    # ============ 视频流处理 ============

    def _on_video_frame(self, frame: "np.ndarray") -> None:
        '''
        :brief 接收视频帧，保留最新一帧
        :param frame: BGR 格式图像帧
        '''
        with self._frame_lock:
            self._latest_frame = frame

    def _capture_frame_b64(self) -> Optional[str]:
        '''
        :brief 捕获最新帧并编码为 base64
        :return: base64 编码的 JPEG 图像，或 None
        '''
        with self._frame_lock:
            frame = self._latest_frame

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

    def _build_messages(self, user_text: str) -> List[Dict[str, str]]:
        '''
        :brief 构建 LLM 消息列表
        :param user_text: 用户输入文本
        :return: OpenAI 格式消息列表
        '''
        messages = [{"role": "system", "content": self._system_prompt}]

        with self._history_lock:
            messages.extend(list(self._history))

        messages.append({"role": "user", "content": user_text})
        return messages

    def _call_llm(
        self,
        messages: List[Dict],
        image_b64: Optional[str] = None,
    ) -> Optional[Dict]:
        '''
        :brief 调用 LLM 并解析响应
        :param messages: 消息列表
        :param image_b64: 可选的 base64 编码图像
        :return: 解析后的字典 {"action": [...], "response": "..."} 或 None
        '''
        if self._provider is None:
            logger.error("[LLMAgent] LLM 提供商未初始化")
            return None

        raw_response = self._provider.chat(messages, image_b64)
        if not raw_response:
            return None

        return self._parse_llm_response(raw_response)

    def _parse_llm_response(self, raw: str) -> Optional[Dict]:
        '''
        :brief 解析 LLM 响应为结构化字典
        :desc 尝试从响应中提取 JSON，支持 Markdown 代码块包裹的 JSON
        :param raw: LLM 原始响应文本
        :return: 解析后的字典或 None
        '''
        text = raw.strip()

        # 移除 Markdown 代码块
        if text.startswith("```"):
            lines = text.split("\n")
            # 去掉首尾的 ``` 行
            lines = [l for l in lines if not l.strip().startswith("```")]
            text = "\n".join(lines).strip()

        # 尝试提取 JSON 对象
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            json_str = text[start:end + 1]
            try:
                result = json.loads(json_str)
                # 规范化结果
                if isinstance(result, dict):
                    action = result.get("action", [])
                    if isinstance(action, str):
                        action = [action]
                    if not isinstance(action, list):
                        action = []
                    response = result.get("response", "")
                    return {"action": action, "response": str(response)}
            except json.JSONDecodeError:
                logger.warning(f"[LLMAgent] JSON 解析失败: {json_str[:100]}")

        # JSON 解析失败，将整个响应作为纯文本回复
        logger.debug("[LLMAgent] 未找到 JSON，使用纯文本响应")
        return {"action": [], "response": text[:200]}

    # ============ 对话历史 ============

    def _add_to_history(self, role: str, content: str) -> None:
        '''
        :brief 添加消息到对话历史
        :param role: "user" 或 "assistant"
        :param content: 消息内容
        '''
        if not content:
            return

        with self._history_lock:
            self._history.append({"role": role, "content": content})
            # 按轮次裁剪（每轮 = user + assistant = 2 条）
            while len(self._history) > self._max_history * 2:
                self._history.pop(0)

        self.stateStore.set(KEY_LLM_AGENT_HISTORY_LENGTH, len(self._history) // 2)

    # ============ 配置构建 ============

    def _build_provider_config(self, module_config: Dict, provider_name: str) -> Dict:
        '''
        :brief 构建提供商配置
        :desc 合并 cloud_api.json 和 llm_agent.json 中的模型配置
        :param module_config: 模块配置
        :param provider_name: 提供商名称
        :return: 提供商配置字典
        '''
        provider_config: Dict[str, Any] = {}

        # 从 cloud_api.json 加载 API 配置
        config_mgr = self.get_config_manager()
        if config_mgr:
            try:
                cloud_config = config_mgr.load("cloud_api")
                api_section = cloud_config.get(provider_name, {})
                provider_config.update(api_section)
            except Exception as e:
                logger.warning(f"[LLMAgent] 加载 cloud_api 配置失败: {e}")

        # 合并模块配置中的模型设置
        models = module_config.get("models", {})
        if "llm" in models:
            provider_config["llm_model"] = models["llm"]
        if "vllm" in models:
            provider_config["vllm_model"] = models["vllm"]

        return provider_config

    @staticmethod
    def _create_provider(name: str, config: Dict) -> Optional[LLMProvider]:
        '''
        :brief 创建 LLM 提供商实例
        :param name: 提供商名称
        :param config: 提供商配置
        :return: LLMProvider 实例或 None
        '''
        providers = {
            "aliyun": AliyunLLMProvider,
        }

        provider_cls = providers.get(name)
        if provider_cls is None:
            logger.error(f"[LLMAgent] 未知的 LLM 提供商: {name}")
            return None

        return provider_cls(config)
