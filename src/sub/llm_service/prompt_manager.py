'''
:brief 提示词模板管理器
:desc 加载 config/prompts/ 下的模板文件，支持变量替换，
      动态组装系统提示词

:author AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本
'''
from __future__ import annotations

import os
from typing import Dict, Optional

from sub.logger import Logger

logger = Logger.get_logger("LLMService.PromptManager")


class PromptManager:
    '''
    :brief 提示词模板管理器
    :desc 从 config/prompts/ 加载模板，支持 {{variable}} 变量替换
    '''

    def __init__(self, prompts_dir: str):
        '''
        :brief 初始化 PromptManager
        :param prompts_dir: 模板文件目录路径（config/prompts/）
        '''
        self._prompts_dir = prompts_dir
        self._cache: Dict[str, str] = {}

    def load_template(self, name: str) -> str:
        '''
        :brief 加载指定模板文件
        :param name: 模板名称（不含扩展名），如 "robot_assistant"
        :return: 模板内容字符串，加载失败返回空字符串
        '''
        if name in self._cache:
            return self._cache[name]

        filepath = os.path.join(self._prompts_dir, f"{name}.md")
        if not os.path.isfile(filepath):
            logger.warning(f"[PromptManager] 模板文件不存在: {filepath}")
            return ""

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            self._cache[name] = content
            logger.debug(f"[PromptManager] 已加载模板: {name} ({len(content)} chars)")
            return content
        except Exception as e:
            logger.error(f"[PromptManager] 加载模板失败 {name}: {e}")
            return ""

    def build_system_prompt(
        self,
        template_name: str = "robot_assistant",
        context: Optional[Dict[str, str]] = None,
    ) -> str:
        '''
        :brief 构建系统提示词
        :desc 加载模板并替换变量。支持的变量：
              {{actions}} — 可用动作库描述
              {{platform}} — 平台信息
              {{context}} — 上下文信息
              {{knowledge}} — RAG 知识检索结果
        :param template_name: 模板名称
        :param context: 变量替换字典 {"variable_name": "value"}
        :return: 组装后的系统提示词
        '''
        template = self.load_template(template_name)
        if not template:
            return ""

        if not context:
            return template

        result = template
        for key, value in context.items():
            placeholder = "{{" + key + "}}"
            result = result.replace(placeholder, str(value) if value is not None else "")

        return result

    def reload(self) -> None:
        '''
        :brief 清除缓存，强制重新加载所有模板
        '''
        self._cache.clear()
        logger.info("[PromptManager] 模板缓存已清除")

    def list_templates(self) -> list:
        '''
        :brief 列出所有可用模板
        :return: 模板名称列表
        '''
        if not os.path.isdir(self._prompts_dir):
            return []
        return [
            f[:-3] for f in os.listdir(self._prompts_dir)
            if f.endswith(".md") and not f.startswith("_")
        ]
