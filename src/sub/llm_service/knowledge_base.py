"""
:brief 轻量 RAG 知识库
:desc 加载 config/knowledge/ 下的 Markdown 知识文件，
      提供关键词匹配检索，将相关片段注入 LLM 提示词上下文

:author AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Tuple

from sub.logger import Logger

logger = Logger.get_logger("LLMService.KnowledgeBase")


class KnowledgeBase:
    """
    :brief 轻量 RAG 知识库
    :desc 基于关键词匹配的文档检索，无额外依赖，适合嵌入式环境
    """

    def __init__(self, knowledge_dir: str):
        """
        :brief 初始化知识库
        :param knowledge_dir: 知识文件目录路径（config/knowledge/）
        """
        self._knowledge_dir = knowledge_dir
        self._chunks: List[Dict[str, str]] = []
        self._loaded = False

    def load_documents(self) -> int:
        """
        :brief 加载所有知识文件并分块
        :return: 加载的文档块数量
        """
        self._chunks.clear()

        if not os.path.isdir(self._knowledge_dir):
            logger.warning(f"[KnowledgeBase] 知识目录不存在: {self._knowledge_dir}")
            self._loaded = True
            return 0

        for filename in sorted(os.listdir(self._knowledge_dir)):
            if not filename.endswith(".md"):
                continue

            filepath = os.path.join(self._knowledge_dir, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()
                chunks = self._split_into_chunks(content, filename)
                self._chunks.extend(chunks)
                logger.debug(f"[KnowledgeBase] 加载 {filename}: {len(chunks)} 块")
            except Exception as e:
                logger.error(f"[KnowledgeBase] 加载失败 {filename}: {e}")

        self._loaded = True
        logger.info(f"[KnowledgeBase] 知识库加载完成，共 {len(self._chunks)} 块")
        return len(self._chunks)

    def search(self, query: str, top_k: int = 3) -> List[Dict[str, str]]:
        """
        :brief 关键词检索
        :desc 从知识库中搜索与查询最相关的文档块
        :param query: 查询文本
        :param top_k: 返回最多 top_k 个结果
        :return: 匹配的文档块列表 [{"title": "...", "content": "...", "source": "..."}]
        """
        if not self._loaded:
            self.load_documents()

        if not self._chunks or not query.strip():
            return []

        keywords = self._extract_keywords(query)
        if not keywords:
            return []

        scored: List[Tuple[float, Dict[str, str]]] = []
        for chunk in self._chunks:
            score = self._compute_score(chunk, keywords)
            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_k]]

    def get_context(self, query: str, top_k: int = 3) -> str:
        """
        :brief 获取格式化的 RAG 上下文
        :desc 检索并格式化为可直接注入提示词的文本
        :param query: 查询文本
        :param top_k: 最多返回 top_k 个结果
        :return: 格式化的知识上下文字符串
        """
        results = self.search(query, top_k)
        if not results:
            return ""

        parts = ["## 参考知识"]
        for i, chunk in enumerate(results, 1):
            title = chunk.get("title", "")
            content = chunk.get("content", "")
            if title:
                parts.append(f"\n### {title}")
            parts.append(content.strip())

        return "\n".join(parts)

    def reload(self) -> None:
        """
        :brief 重新加载知识库
        """
        self._loaded = False
        self.load_documents()

    # ============ 私有方法 ============

    @staticmethod
    def _split_into_chunks(content: str, source: str) -> List[Dict[str, str]]:
        """
        :brief 按标题将文档分块
        :param content: 文档全文
        :param source: 来源文件名
        :return: 文档块列表
        """
        chunks = []
        current_title = ""
        current_lines: List[str] = []

        for line in content.split("\n"):
            if line.startswith("#"):
                if current_title or current_lines:
                    text = "\n".join(current_lines).strip()
                    chunks.append(
                        {
                            "title": current_title,
                            "content": text,
                            "source": source,
                        }
                    )
                current_title = line.lstrip("#").strip()
                current_lines = []
            else:
                current_lines.append(line)

        if current_title or current_lines:
            text = "\n".join(current_lines).strip()
            chunks.append(
                {
                    "title": current_title,
                    "content": text,
                    "source": source,
                }
            )

        return chunks

    @staticmethod
    def _extract_keywords(query: str) -> List[str]:
        """
        :brief 从查询中提取关键词
        :param query: 查询文本
        :return: 关键词列表（去重、小写）
        """
        # 中英文分词：按空格和标点分割
        tokens = re.split(r'[\s,，。！？、；：""' "（）\(\)\[\]\{\}]+", query)
        # 过滤空串和过短的词
        keywords = []
        seen = set()
        for token in tokens:
            t = token.strip().lower()
            if len(t) > 1 and t not in seen:
                seen.add(t)
                keywords.append(t)
        return keywords

    @staticmethod
    def _compute_score(chunk: Dict[str, str], keywords: List[str]) -> float:
        """
        :brief 计算文档块与关键词的匹配分数
        :param chunk: 文档块
        :param keywords: 关键词列表
        :return: 匹配分数
        """
        title_lower = chunk.get("title", "").lower()
        content_lower = chunk.get("content", "").lower()
        score = 0.0
        for kw in keywords:
            content_count = content_lower.count(kw)
            title_count = title_lower.count(kw)
            # 内容匹配 1x，标题匹配 3x（分开计算避免重复）
            score += content_count + title_count * 3
        return score


__all__ = ["KnowledgeBase"]
