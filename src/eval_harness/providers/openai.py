"""OpenAI Provider —— 封装 OpenAI API 调用，内置指数退避重试。

重试策略：
  - 次数: 3 次
  - 退避: 1s → 2s → 4s（最长 30s）
  - 覆盖: 429 (限流) / 超时 / 连接失败 / 5xx 服务端错误
"""

from __future__ import annotations

import logging
import os

from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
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
    """OpenAI chat completions API 适配器。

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
        self._client = OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
            max_retries=0,
        )
        self._max_retries = max_retries

    def complete(
        self,
        messages: list[dict[str, str]],
        model: str = "gpt-4o",
        **kwargs,
    ) -> str:
        """发送消息并返回 LLM 回复（带重试）。

        Args:
            messages: 聊天消息列表。
            model: 模型名称。
            **kwargs: 传递给 API 的额外参数（temperature、max_tokens 等）。

        Returns:
            LLM 文本回复。
        """
        return self._complete_with_retry(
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
    def _complete_with_retry(
        self,
        messages: list[dict[str, str]],
        model: str,
        **kwargs,
    ) -> str:
        """实际的 API 调用（被 @retry 装饰器包裹）。"""
        response = self._client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            **kwargs,
        )
        return response.choices[0].message.content or ""
