"""Provider 层 —— LLM 提供者抽象 + 编译期静态注册表。

Provider 是对不同 LLM 公司 API 的适配器：
  - 对外暴露统一接口 complete(messages, model) → str
  - 对内封装 HTTP 调用、重试、错误处理

新增 Provider 只需两步：
  1. 继承 BaseProvider，实现 complete()
  2. 在本文件底部加一行 register("xxx", XxxProvider)
"""

from __future__ import annotations

from .base import BaseProvider
from .openai import OpenAIProvider

try:
    from .anthropic import AnthropicProvider
except ImportError:
    AnthropicProvider = None  # anthropic SDK 未安装时跳过

_registry: dict[str, type[BaseProvider]] = {}


def register(name: str, cls: type[BaseProvider]) -> None:
    """注册一个 Provider 类。

    Raises:
        ValueError: 名字已存在。
    """
    if name in _registry:
        raise ValueError(f"Provider '{name}' 已注册，不能重复")
    _registry[name] = cls


def get(name: str) -> type[BaseProvider]:
    """按名字查找 Provider 类（不实例化）。

    Raises:
        KeyError: 名字未注册。
    """
    if name not in _registry:
        available = ", ".join(sorted(_registry.keys()))
        raise KeyError(f"未知 Provider '{name}'。可用: {available}")
    return _registry[name]


def list_all() -> list[str]:
    """返回所有已注册 Provider 的名称。"""
    return sorted(_registry.keys())


def create(name: str, **kwargs) -> BaseProvider:
    """按名字创建 Provider 实例。"""
    cls = get(name)
    return cls(**kwargs)


register("openai", OpenAIProvider)

if AnthropicProvider is not None:
    register("anthropic", AnthropicProvider)

__all__ = ["BaseProvider", "OpenAIProvider", "register", "get", "list_all", "create"]