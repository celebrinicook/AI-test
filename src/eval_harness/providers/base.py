"""Provider 抽象基类 —— 异步接口。

所有 LLM Provider 必须继承此类并实现 async complete() 方法。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseProvider(ABC):
    """Provider 抽象基类 —— 所有 LLM 后端都实现这个异步接口。"""

    name: str = "base"

    @abstractmethod
    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        **kwargs: Any,
    ) -> str:
        """异步发送消息给 LLM，返回文本响应。

        Args:
            messages: 聊天消息列表（OpenAI 格式）。
            model: 模型标识，如 'gpt-4o'。
            **kwargs: Provider 专属参数（temperature、max_tokens 等）。

        Returns:
            LLM 的文本回复。
        """
        ...
