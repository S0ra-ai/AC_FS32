'''
:brief LLM Service 状态键定义
:desc 定义 LLM Service 模块在 StateStore 中使用的键

:author AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本
'''
from __future__ import annotations

'''
LLM Service 是否就绪
:type bool
:values True=至少一个 Provider 已初始化, False=未就绪
'''
KEY_LLM_SERVICE_READY = "llm_service.ready"

'''
当前活跃的 Provider 名称
:type str
:values Provider 配置名，如 "aliyun", "openai", "ollama"
'''
KEY_LLM_SERVICE_ACTIVE_PROVIDER = "llm_service.active_provider"

'''
已注册的 Provider 列表（JSON 字符串）
:type str
:values JSON 数组，如 '["aliyun", "openai"]'
'''
KEY_LLM_SERVICE_PROVIDERS = "llm_service.providers"

'''
当前默认模型名称
:type str
:values 模型标识符，如 "qwen-max-latest"
'''
KEY_LLM_SERVICE_DEFAULT_MODEL = "llm_service.default_model"

'''
当前视觉模型名称
:type str
:values 模型标识符，如 "qwen-vl-max-latest"
'''
KEY_LLM_SERVICE_VISION_MODEL = "llm_service.vision_model"
