"""
:brief LLM Agent 模块状态键定义
:desc 定义 LLM Agent 模块在 StateStore 中使用的键

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

"""
LLM Agent 是否就绪
:type bool
:values True=已初始化且 API 可用, False=未就绪
"""
KEY_LLM_AGENT_READY = "llm_agent.ready"

"""
当前使用的 LLM 模型名称
:type str
:values 模型标识符，如 "qwen-max-latest"
"""
KEY_LLM_AGENT_MODEL = "llm_agent.current_model"

"""
当前使用的 VLLM（视觉）模型名称
:type str
:values 模型标识符，如 "qwen-vl-max-latest"
"""
KEY_LLM_AGENT_VLLM_MODEL = "llm_agent.current_vllm_model"

"""
对话历史长度
:type int
:values 当前对话轮次数
"""
KEY_LLM_AGENT_HISTORY_LENGTH = "llm_agent.history_length"

"""
是否启用视觉能力
:type bool
:values True=启用视觉模型, False=纯文本模式
"""
KEY_LLM_AGENT_VISION_ENABLED = "llm_agent.vision_enabled"

"""
上次请求是否成功
:type bool
:values True=成功, False=失败
"""
KEY_LLM_AGENT_LAST_SUCCESS = "llm_agent.last_success"

"""
LLM Agent 是否正在处理请求
:type bool
:values True=处理中, False=空闲
"""
KEY_LLM_AGENT_BUSY = "llm_agent.busy"
