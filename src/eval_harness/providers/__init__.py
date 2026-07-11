#（============================================================================
#（  providers/__init__.py  ——  "灶台注册表"：所有 Provider 的集中管理
#（  
#（  __init__.py 在 Python 中有特殊含义：它把一个文件夹变成了"包"（package）。
#（  其他代码可以这样导入：from eval_harness.providers import create
#（  
#（  本文件的职责是"注册表模式"：
#（    1. 有一个字典 _registry，用来存"名字 → 类"的对应关系
#（    2. 提供 register() / get() / create() / list_all() 四个操作
#（    3. 在文件底部，把所有可用的 Provider 注册进去
#（  
#（  为什么需要注册表？
#（    如果没有注册表，engine/runner.py 就需要这样写：
#（      if provider_name == "openai":
#（          p = OpenAIProvider(...)
#（      elif provider_name == "anthropic":
#（          p = AnthropicProvider(...)
#（    每次加新 Provider 都要改 runner.py 的代码。
#（    
#（    有了注册表，runner.py 只要一行：
#（      p = create_provider(suite.provider)
#（    加新 Provider 只需要在本文件底部加一行 register()，runner.py 不用改。
#（    这就是解耦——runner 不依赖具体的 Provider 类，只依赖这个注册表。
#（
#（  谁依赖这个文件？
#（    engine/runner.py  —— 调 create() 来创建 Provider 实例
#（============================================================================）

"""Provider 层 —— LLM 提供者抽象 + 编译期静态注册表。

Provider 是对不同 LLM 公司 API 的适配器：
  - 对外暴露统一接口 complete(messages, model) → str
  - 对内封装 HTTP 调用、重试、错误处理

新增 Provider 只需两步：
  1. 继承 BaseProvider，实现 complete()
  2. 在本文件底部加一行 register("xxx", XxxProvider)
"""

from __future__ import annotations

#（ 导入 BaseProvider（接口规范）和 OpenAIProvider（实际实现））
from .base import BaseProvider
from .openai import OpenAIProvider

#（ ---- 静态注册表 ----）
#（ _registry 是一个字典：key = Provider 的名字（字符串），value = Provider 的类）
#（ 名字用下划线开头 _registry，表示"内部使用，外部不要碰"）
_registry: dict[str, type[BaseProvider]] = {}


def register(name: str, cls: type[BaseProvider]) -> None:
    #（ 注册一个 Provider。比如 register("openai", OpenAIProvider)）
    #（ 这样后面 create("openai") 就能找到 OpenAIProvider 这个类）
    
    #（ 如果名字被重复注册，报错——防止不小心覆盖）
    if name in _registry:
        raise ValueError(f"Provider '{name}' 已注册，不能重复")
    
    #（ 把名字和类存进字典）
    _registry[name] = cls


def get(name: str) -> type[BaseProvider]:
    #（ 按名字查找 Provider 的类（不创建实例））
    #（ 比如 get("openai") 返回 OpenAIProvider 这个类本身）
    
    #（ 如果找不到，报错）
    if name not in _registry:
        available = ", ".join(sorted(_registry.keys()))
        raise KeyError(f"未知 Provider '{name}'。可用: {available}")
    
    #（ 返回这个类）
    return _registry[name]


def list_all() -> list[str]:
    #（ 返回所有已注册的 Provider 的名字列表）
    #（ 主要用于 eval-harness list 命令展示给用户）
    return sorted(_registry.keys())


def create(name: str, **kwargs) -> BaseProvider:
    #（ 按名字创建 Provider 实例——这是 engine/runner.py 实际调用的函数）
    #（ 
    #（ runner.py 调用 create("openai", api_key="sk-xxx") → 
    #（   1. get("openai") 找到 OpenAIProvider 类
    #（   2. OpenAIProvider(api_key="sk-xxx") 创建实例
    #（   3. 返回这个实例
    #（
    #（ **kwargs 的意思是：create 收到的所有额外参数，都原样传给构造函数）
    
    #（ 先根据名字找到类）
    cls = get(name)
    
    #（ 然后创建实例，把额外参数传进去）
    return cls(**kwargs)


#（ ---- 编译期注册（也就是"在程序启动时就注册好"）----）
#（ 新增 Provider 只需要在这下面加一行 register() 就可以了）

register("openai", OpenAIProvider)

#（ __all__ 定义了 from eval_harness.providers import * 时，会导入哪些东西）
__all__ = ["BaseProvider", "OpenAIProvider", "register", "get", "list_all", "create"]