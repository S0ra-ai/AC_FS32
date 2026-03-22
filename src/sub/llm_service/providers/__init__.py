'''
:brief Provider 注册表
:desc 自动发现并管理 LLM Provider 插件。
      内置 Provider 从本目录加载，自定义 Provider 从 custom_providers_path 加载。

:author AI
:date 2025/07/15
:version 2.0.0
:history
    2.0.0 - 2025/07/15
        :brief 统一为 OpenAICompatibleProvider，移除独立 Provider 实现
    1.0.0 - 2025/07/15
        :brief 初始版本
'''
from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path
from typing import Dict, Optional, Type

from .base import LLMProvider
from .openai_compatible import OpenAICompatibleProvider
from sub.logger import Logger

logger = Logger.get_logger("LLMService.Providers")

# 内置 Provider 映射：class 名 → 类
_BUILTIN_PROVIDERS: Dict[str, Type[LLMProvider]] = {
    "OpenAICompatibleProvider": OpenAICompatibleProvider,
    # 向后兼容：旧配置文件中的类名映射到新类
    "AliyunLLMProvider": OpenAICompatibleProvider,
    "OpenAIProvider": OpenAICompatibleProvider,
    "OllamaProvider": OpenAICompatibleProvider,
}


class ProviderRegistry:
    '''
    :brief Provider 注册表
    :desc 管理内置和自定义 LLM Provider 的注册与实例化
    '''

    def __init__(self):
        self._registry: Dict[str, Type[LLMProvider]] = dict(_BUILTIN_PROVIDERS)

    def load_custom_providers(self, custom_path: str) -> None:
        '''
        :brief 从指定目录加载自定义 Provider
        :desc 扫描目录下所有 .py 文件，查找 LLMProvider 子类并注册
        :param custom_path: 自定义 Provider 目录路径
        '''
        if not custom_path or not os.path.isdir(custom_path):
            return

        for filename in os.listdir(custom_path):
            if not filename.endswith(".py") or filename.startswith("_"):
                continue

            filepath = os.path.join(custom_path, filename)
            module_name = f"custom_llm_provider_{filename[:-3]}"

            try:
                spec = importlib.util.spec_from_file_location(module_name, filepath)
                if spec is None or spec.loader is None:
                    continue
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                spec.loader.exec_module(module)

                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type)
                        and issubclass(attr, LLMProvider)
                        and attr is not LLMProvider
                    ):
                        if attr_name in self._registry:
                            logger.warning(
                                f"[ProviderRegistry] 自定义 Provider '{attr_name}' "
                                f"与已注册类名冲突，跳过"
                            )
                            continue
                        self._registry[attr_name] = attr
                        logger.info(f"[ProviderRegistry] 注册自定义 Provider: {attr_name}")

            except Exception as e:
                logger.error(f"[ProviderRegistry] 加载自定义 Provider 失败 {filename}: {e}")

    def get_provider_class(self, class_name: str) -> Optional[Type[LLMProvider]]:
        '''
        :brief 根据类名获取 Provider 类
        :param class_name: Provider 类名
        :return: Provider 类或 None
        '''
        return self._registry.get(class_name)

    def create_provider(self, class_name: str, config: dict) -> Optional[LLMProvider]:
        '''
        :brief 创建 Provider 实例
        :param class_name: Provider 类名
        :param config: Provider 配置
        :return: Provider 实例或 None
        '''
        cls = self.get_provider_class(class_name)
        if cls is None:
            logger.error(f"[ProviderRegistry] 未找到 Provider: {class_name}")
            return None
        try:
            return cls(config)
        except Exception as e:
            logger.error(
                f"[ProviderRegistry] 创建 Provider 失败 {class_name}: {e}",
                exc_info=True,
            )
            return None

    def list_providers(self) -> Dict[str, str]:
        '''
        :brief 列出所有已注册的 Provider
        :return: {类名: 模块路径}
        '''
        return {
            name: cls.__module__
            for name, cls in self._registry.items()
        }


__all__ = ["ProviderRegistry", "LLMProvider"]
