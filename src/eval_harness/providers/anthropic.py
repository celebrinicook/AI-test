"""Anthropic Provider —— 封装 Anthropic API，与 OpenAI Provider 接口一致。

验证了 Provider 抽象（BaseProvider）的通用性：
  OpenAI 和 Anthropic API 完全不同，但对 engine/runner.py 来说，
  调用的都是 await provider.complete(messages, model) → str。
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from anthropic import Anthropic as AnthropicSync
from anthropic import (
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from eval_harness.config import settings

from .base import BaseProvider

logger = logging.getLogger(__name__)

# 可重试异常
RETRYABLE_EXCEPTIONS = (
    RateLimitError,
    APITimeoutError,
    InternalServerError,
)


class AnthropicProvider(BaseProvider):
    """Anthropic Messages API 适配器。

    注意：Anthropic 的 API 格式与 OpenAI 不同，但 Provider 层
    封装了这一差异，对上层暴露统一接口。
    """

    name = "anthropic"

    def __init__(
        self,
        api_key: str | None = None,
        max_retries: int = 3,
    ):
        self._client = AnthropicSync(
            api_key=api_key or settings.anthropic_api_key,
            max_retries=0,
        )
        self._max_retries = max_retries

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str = "claude-sonnet-4-20250514",
        **kwargs: Any,
    ) -> str:
        # Anthropic 的 message API 要求 system 从 messages 里拆出来
        system: str | None = None
        chat_messages = messages
        if messages and messages[0].get("role") == "system":
            system = messages[0]["content"]
            chat_messages = messages[1:]

        return await self._complete_with_retry(
            model=model,
            system=system,
            messages=chat_messages,
            max_tokens=kwargs.pop("max_tokens", 2048),
            **kwargs,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def _complete_with_retry(
        self,
        model: str,
        system: str | None,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> str:
        # 使用同步 client，用 asyncio.to_thread 避免阻塞
        def _call() -> str:
            msg = self._client.messages.create(
                model=model,
                system=system,
                messages=messages,
                **kwargs,
            )
            # 提取文本内容
            text = ""
            for block in msg.content:
                if block.type == "text":
                    text += block.text
            return text

        return await asyncio.to_thread(_call)
