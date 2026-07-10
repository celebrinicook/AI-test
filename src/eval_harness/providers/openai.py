"""OpenAI Provider —— 基于 AsyncOpenAI，内置指数退避重试。

架构:
  - 使用 openai.AsyncOpenAI 客户端
  - tenacity @retry 原生支持 async 函数
  - 重试覆盖: 429 (限流) / 超时 / 连接失败 / 5xx
"""

from __future__ import annotations

import logging
import os

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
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

from .base import BaseProvider

logger = logging.getLogger(__name__)

# 可重试异常 —— 网络层面的瞬时故障，重试大概率恢复
RETRYABLE_EXCEPTIONS = (
    RateLimitError,          # 429 — 请求过于频繁
    APITimeoutError,         # 请求超时
    APIConnectionError,      # 网络连接失败
    InternalServerError,     # 500 — OpenAI 服务端瞬态错误
)


class OpenAIProvider(BaseProvider):
    """OpenAI chat completions API 适配器（异步）。

    内置重试: 指数退避，最多 3 次，覆盖限流/超时/连接/5xx。
    """

    name = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        max_retries: int = 3,
    ):
        # max_retries=0: 关闭 OpenAI SDK 自带重试，由 tenacity 统一管理
        self._client = AsyncOpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
            max_retries=0,
        )
        self._max_retries = max_retries

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str = "gpt-4o",
        **kwargs,
    ) -> str:
        """异步发送消息并返回 LLM 回复（带重试）。"""
        return await self._complete_with_retry(
            messages=messages,
            model=model,
            temperature=kwargs.pop("temperature", 0.0),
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
        messages: list[dict[str, str]],
        model: str,
        **kwargs,
    ) -> str:
        """实际的异步 API 调用（被 @retry 装饰器包裹）。"""
        response = await self._client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            **kwargs,
        )
        return response.choices[0].message.content or ""
