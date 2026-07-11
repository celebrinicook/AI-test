#（============================================================================
#（  providers/openai.py  ——  "具体灶台"：真的去调 OpenAI 的 API
#（  
#（  base.py 是"设计图"（规定要有 complete 方法），
#（  本文件是"具体实现"：真的去发 HTTP 请求给 OpenAI，拿回 LLM 回复。
#（  
#（  核心理解：这个文件做的事情，就跟你打开浏览器访问 chatgpt.com 一样。
#（  你输入"你好"，它经过网络发给 OpenAI 服务器，服务器返回回答。
#（  这里只是用代码来自动完成这个过程。
#（  
#（  额外功能：如果网络不好或 OpenAI 服务器繁忙，自动重试（最多 3 次）。
#（  
#（  谁依赖这个文件？
#（    providers/__init__.py  —— 把它注册到注册表，让 runner 能找到它
#（============================================================================）

"""OpenAI Provider —— 基于 AsyncOpenAI，内置指数退避重试。

架构:
  - 使用 openai.AsyncOpenAI 客户端
  - tenacity @retry 原生支持 async 函数
  - 重试覆盖: 429 (限流) / 超时 / 连接失败 / 5xx
"""

from __future__ import annotations

import logging
import os

#（ openai 库提供 AsyncOpenAI：异步的 OpenAI 客户端）
#（ 各种 Error 类型：OpenAI API 可能抛出的异常，我们需要分别处理）
from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

#（ tenacity 是"重试"库：当一个函数执行失败时，自动重新执行）
#（ retry = "重试这个函数", stop_after_attempt = "最多重试几次"）
#（ wait_exponential = "每次重试等多久（指数级增长）"）
#（ before_sleep_log = "重试前打印日志", retry_if_exception_type = "只重试某些特定错误"）
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

#（ 继承 base.py 里的 BaseProvider）
from .base import BaseProvider

logger = logging.getLogger(__name__)

#（ 可重试的异常类型列表 —— 这些错误重试后大概率能恢复）
#（ 就像网络断了重新连接、限流了等一下再试）
RETRYABLE_EXCEPTIONS = (
    RateLimitError,          #（ 429 — 请求太多被限流，等一下再试）
    APITimeoutError,         #（ 请求超时，网络可能暂时不好）
    APIConnectionError,      #（ 网络连接失败，比如你的 Wi-Fi 断了一下）
    InternalServerError,     #（ 500 — OpenAI 自己的服务器出问题了，等一下可能恢复）
)


class OpenAIProvider(BaseProvider):
    #（ BaseProvider 规定了"必须有 complete 方法"）
    #（ OpenAIProvider 实现了这个 complete 方法——用 OpenAI 的 API）
    #（ 
    #（ 如果你以后要加 AnthropicProvider，也是同样的结构：
    #（   继承 BaseProvider → 实现 complete() → 注册到注册表）

    name = "openai"

    def __init__(
        self,
        api_key: str | None = None,      #（ OpenAI 的 API 密钥）
        base_url: str | None = None,     #（ API 地址，默认是 api.openai.com）
        max_retries: int = 3,             #（ 最大重试次数）
    ):
        #（ 创建 AsyncOpenAI 客户端（异步的））
        #（ max_retries=0：关掉 OpenAI SDK 自带的重试，用 tenacity 统一管理）
        #（ api_key 和 base_url 都支持从环境变量读取）
        self._client = AsyncOpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
            max_retries=0,
        )
        self._max_retries = max_retries

    async def complete(
        self,
        messages: list[dict[str, str]],   #（ 消息列表，如 [{"role": "user", "content": "你好"}]）
        model: str = "gpt-4o",             #（ 模型名）
        **kwargs,                          #（ 额外参数，如 temperature=0.0）
    ) -> str:
        """异步发送消息并返回 LLM 回复（带重试）。"""
        #（ 调用 _complete_with_retry，这个函数被 @retry 包裹了）
        #（ 如果失败会自动重试）
        return await self._complete_with_retry(
            messages=messages,
            model=model,
            #（ pop 的意思是：从 kwargs 里取出这些参数，如果有的话）
            #（ 如果用户没有传 temperature，默认用 0.0）
            temperature=kwargs.pop("temperature", 0.0),
            max_tokens=kwargs.pop("max_tokens", 2048),
            **kwargs,  #（ 剩下的参数全部传给 OpenAI API）
        )

    #（ @retry 是 tenacity 的重试装饰器）
    #（ 相当于："如果这个函数抛出了 RETRYABLE_EXCEPTIONS 中的异常，就自动重试"）
    @retry(
        stop=stop_after_attempt(3),                     #（ 最多尝试 3 次（1 次原始 + 2 次重试））
        wait=wait_exponential(multiplier=1, min=1, max=30),  #（ 等待时间：1s → 2s → 4s → ...（最多 30s））
        retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),  #（ 只重试网络相关的错误）
        before_sleep=before_sleep_log(logger, logging.WARNING),  #（ 重试前打印警告日志）
        reraise=True,  #（ 如果 3 次都失败，把最后一次异常抛出来）
    )
    async def _complete_with_retry(
        self,
        messages: list[dict[str, str]],
        model: str,
        **kwargs,
    ) -> str:
        #（ 这就是"真正调用 LLM"的那一行代码！）
        #（ 它做的事情和你用浏览器访问 chat.openai.com 一模一样）
        #（ 只不过这里是代码自动完成的）
        
        #（ 调用 OpenAI 的 Chat Completion API）
        response = await self._client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            **kwargs,
        )
        
        #（ 从 API 返回的结果中提取 LLM 的回复文本）
        #（ response.choices[0] = 第一个回复（通常只有一个））
        #（ .message.content = 回复的内容文本）
        #（ 如果内容为空，返回空字符串 ""）
        return response.choices[0].message.content or ""