"""OpenAI provider implementation — with retry and timeout."""

from __future__ import annotations

import logging
import os

from openai import (
    APIError,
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

# Retryable exceptions — transient failures that resolve on retry.
RETRYABLE_EXCEPTIONS = (
    RateLimitError,         # 429 — too many requests
    APITimeoutError,        # Request timed out
    APIConnectionError,     # Network-level failure
    InternalServerError,    # 500 — OpenAI-side blip
)


class OpenAIProvider(BaseProvider):
    """Calls the OpenAI chat completions API.

    Built-in retry: exponential backoff over 3 attempts,
    covering rate limits, timeouts, connection errors, and 5xx.
    """

    name = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        max_retries: int = 3,
    ):
        self._client = OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
            max_retries=0,  # We handle retries ourselves via tenacity
        )
        self._max_retries = max_retries

    def complete(
        self,
        messages: list[dict[str, str]],
        model: str = "gpt-4o",
        **kwargs,
    ) -> str:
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
        response = self._client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            **kwargs,
        )
        return response.choices[0].message.content or ""
