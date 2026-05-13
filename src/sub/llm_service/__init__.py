"""
:brief LLM Service 子模块
:desc LLM 接口管理服务。负责 Provider 生命周期、多 Provider 管理、
      提示词模板加载、RAG 知识检索。其他模块通过 StateStore 获取 Provider
      引用或通过事件请求 LLM 服务。

      支持功能：
      - 多 Provider 管理（通用 OpenAI 兼容 / 自定义）
      - 配置驱动的默认 Provider 和模型选择
      - 运行时 Provider 热切换
      - 提示词模板管理（config/prompts/）
      - RAG 知识库检索（config/knowledge/）

:author AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本，从 llm_agent 拆分 Provider 管理
"""

from __future__ import annotations

import json
import threading
from typing import Dict, List, Optional, TYPE_CHECKING

from core.init.submod import SubModule
from sub.logger import Logger
from .providers import ProviderRegistry, LLMProvider
from .prompt_manager import PromptManager
from .knowledge_base import KnowledgeBase
from .events import LLMServiceReadyEvent, LLMProviderSwitchEvent, LLMModelSwitchEvent
from .states import (
    KEY_LLM_SERVICE_READY,
    KEY_LLM_SERVICE_ACTIVE_PROVIDER,
    KEY_LLM_SERVICE_PROVIDERS,
    KEY_LLM_SERVICE_DEFAULT_MODEL,
    KEY_LLM_SERVICE_VISION_MODEL,
)

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore

logger = Logger.get_logger("LLMService")


class LLMService(SubModule):
    """
    :brief LLM Service 子模块
    :desc 管理 LLM Provider 连接、提示词模板、知识检索
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "llm_service"

        self._registry = ProviderRegistry()
        self._providers: Dict[str, LLMProvider] = {}
        self._active_provider_name: str = ""
        self._active_provider: Optional[LLMProvider] = None
        self._prompt_manager: Optional[PromptManager] = None
        self._knowledge_base: Optional[KnowledgeBase] = None
        self._lock = threading.Lock()
        self._ready = False

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化 LLM Service
        """
        try:
            config = self._load_config("llm_service", kwargs)

            # 1. 加载自定义 Provider
            custom_path = config.get("custom_providers_path", "")
            if custom_path:
                self._registry.load_custom_providers(custom_path)

            # 2. 初始化所有已启用的 Provider
            providers_config = config.get("providers", {})
            default_provider = config.get("default_provider", "")
            global_timeout = config.get("request_timeout", 30.0)
            global_retries = config.get("max_retries", 2)

            enabled_names = []
            for name, prov_config in providers_config.items():
                if not prov_config.get("enabled", False):
                    continue

                class_name = prov_config.get("class", "")
                if not class_name:
                    logger.warning(f"[LLMService] Provider '{name}' 缺少 class 配置")
                    continue

                # 注入全局默认值
                prov_config.setdefault("timeout", global_timeout)
                prov_config.setdefault("max_retries", global_retries)

                provider = self._registry.create_provider(class_name, prov_config)
                if provider and provider.initialize():
                    self._providers[name] = provider
                    enabled_names.append(name)
                    logger.info(f"[LLMService] Provider '{name}' ({class_name}) 初始化成功")
                else:
                    logger.warning(f"[LLMService] Provider '{name}' 初始化失败")

            # 3. 设置默认 Provider
            if default_provider and default_provider in self._providers:
                self._active_provider_name = default_provider
                self._active_provider = self._providers[default_provider]
            elif self._providers:
                first_name = list(self._providers.keys())[0]
                self._active_provider_name = first_name
                self._active_provider = self._providers[first_name]
            else:
                logger.error("[LLMService] 无已启用的 Provider")

            # 4. 初始化 Prompt Manager
            config_mgr = self.get_config_manager()
            prompts_path = ""
            knowledge_path = ""
            if config_mgr:
                from config import CONFIG_PATH

                prompts_path = str(CONFIG_PATH / "prompts")
                knowledge_path = str(CONFIG_PATH / "knowledge")

            self._prompt_manager = PromptManager(prompts_path)
            self._knowledge_base = KnowledgeBase(knowledge_path)

            # 5. 注册到 StateStore
            is_ready = self._active_provider is not None
            self.stateStore.set(KEY_LLM_SERVICE_READY, is_ready)
            self.stateStore.set(KEY_LLM_SERVICE_ACTIVE_PROVIDER, self._active_provider_name)
            self.stateStore.set(KEY_LLM_SERVICE_PROVIDERS, json.dumps(enabled_names))

            if self._active_provider:
                model_info = self._active_provider.get_model_info()
                self.stateStore.set(KEY_LLM_SERVICE_DEFAULT_MODEL, model_info.get("default", ""))
                self.stateStore.set(KEY_LLM_SERVICE_VISION_MODEL, model_info.get("vision", ""))

            # 注册 Provider 引用供其他模块使用
            self.stateStore.set("llm_service.provider", self._active_provider)
            self.stateStore.set("llm_service.prompt_manager", self._prompt_manager)
            self.stateStore.set("llm_service.knowledge_base", self._knowledge_base)

            # 6. 订阅事件
            self.subscribe_events()

            # 7. 发布就绪事件
            if is_ready:
                self.eventBus.publish(
                    LLMServiceReadyEvent(
                        source=self.module_name,
                        provider_name=self._active_provider_name,
                        model_info=json.dumps(self._active_provider.get_model_info()),
                    )
                )

            self._initialized = True
            self._ready = is_ready
            logger.info(f"[LLMService] 初始化完成 active={self._active_provider_name} providers={enabled_names}")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")

    def shutdown(self) -> None:
        """
        :brief 关闭 LLM Service
        """
        self.unsubscribe_events()

        for name, provider in self._providers.items():
            try:
                provider.shutdown()
            except Exception as e:
                logger.error(f"[LLMService] 关闭 Provider '{name}' 失败: {e}")

        self._providers.clear()
        self._active_provider = None
        self._active_provider_name = ""
        self._ready = False

        self.stateStore.set(KEY_LLM_SERVICE_READY, False)
        self.stateStore.set("llm_service.provider", None)
        self.stateStore.set("llm_service.prompt_manager", None)
        self.stateStore.set("llm_service.knowledge_base", None)

        self._initialized = False
        logger.info("[LLMService] 已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(LLMProviderSwitchEvent, self._on_provider_switch)
        self.eventBus.subscribe(LLMModelSwitchEvent, self._on_model_switch)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(LLMProviderSwitchEvent, self._on_provider_switch)
        self.eventBus.unsubscribe(LLMModelSwitchEvent, self._on_model_switch)

    # ============ 事件处理 ============

    def _on_provider_switch(self, event: LLMProviderSwitchEvent) -> None:
        """
        :brief 切换活跃 Provider（线程安全）
        """
        name = event.provider_name
        with self._lock:
            if name not in self._providers:
                logger.warning(f"[LLMService] Provider '{name}' 不可用")
                return

            self._active_provider_name = name
            self._active_provider = self._providers[name]

            self.stateStore.set(KEY_LLM_SERVICE_ACTIVE_PROVIDER, name)
            self.stateStore.set("llm_service.provider", self._active_provider)

            model_info = self._active_provider.get_model_info()
            self.stateStore.set(KEY_LLM_SERVICE_DEFAULT_MODEL, model_info.get("default", ""))
            self.stateStore.set(KEY_LLM_SERVICE_VISION_MODEL, model_info.get("vision", ""))

        logger.info(f"[LLMService] 已切换至 Provider: {name}")

        self.eventBus.publish(
            LLMServiceReadyEvent(
                source=self.module_name,
                provider_name=name,
                model_info=json.dumps(model_info),
            )
        )

    def _on_model_switch(self, event: LLMModelSwitchEvent) -> None:
        """
        :brief 切换活跃 Provider 的模型
        """
        if not self._active_provider or not event.model_name:
            return

        self._active_provider.set_model(event.model_type, event.model_name)

        model_info = self._active_provider.get_model_info()
        self.stateStore.set(KEY_LLM_SERVICE_DEFAULT_MODEL, model_info.get("default", ""))
        self.stateStore.set(KEY_LLM_SERVICE_VISION_MODEL, model_info.get("vision", ""))

        logger.info(f"[LLMService] 模型切换: {event.model_type}={event.model_name}")

    # ============ 公共 API ============

    def get_provider(self, name: Optional[str] = None) -> Optional[LLMProvider]:
        """
        :brief 获取 Provider 实例
        :param name: Provider 名称，None 则返回活跃 Provider
        :return: LLMProvider 实例或 None
        """
        if name:
            return self._providers.get(name)
        return self._active_provider

    def list_providers(self) -> List[str]:
        """
        :brief 列出所有已初始化的 Provider 名称
        """
        return list(self._providers.keys())

    def chat(
        self,
        messages: List[Dict],
        image_b64: Optional[str] = None,
        provider_name: Optional[str] = None,
    ) -> str:
        """
        :brief 统一聊天接口
        :param messages: OpenAI 格式消息列表
        :param image_b64: 可选的 base64 编码图像
        :param provider_name: 指定 Provider，None 使用活跃 Provider
        :return: 模型响应文本
        """
        if not self._ready:
            logger.error("[LLMService] 服务未就绪")
            return ""
        with self._lock:
            provider = self.get_provider(provider_name)
        if provider is None:
            logger.error("[LLMService] 无可用 Provider")
            return ""
        return provider.chat(messages, image_b64)

    def get_prompt_manager(self) -> Optional[PromptManager]:
        """
        :brief 获取 PromptManager 实例
        """
        return self._prompt_manager

    def get_knowledge_base(self) -> Optional[KnowledgeBase]:
        """
        :brief 获取 KnowledgeBase 实例
        """
        return self._knowledge_base
