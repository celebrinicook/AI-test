#（============================================================================
#（  providers/base.py  ——  "灶台设计图"（抽象基类）
#（  
#（  本文件定义了一个"接口规范"：所有 Provider 必须有 async complete() 这个方法。
#（  
#（  为什么需要这个文件？
#（    因为未来可能有多个 Provider（OpenAI、Anthropic、本地模型...）
#（    每个 Provider 的调用方式不同，但都需要有 complete() 这个方法。
#（    有了这个"设计图"，engine/runner.py 就可以统一调 complete()，
#（    不管底层是 OpenAI 还是 Anthropic，runer 的代码都不用改。
#（    
#（    这就是 面向接口编程：runner 依赖的是"接口"（BaseProvider），
#（    而不是"具体的 OpenAIProvider"。
#（    这样将来加新的 Provider，runner 的代码一行都不用改。
#（  
#（  谁依赖这个文件？
#（    providers/openai.py  —— 继承 BaseProvider
#（    engine/runner.py     —— 用到 BaseProvider 这个类型（但不直接依赖具体类）
#（============================================================================）

"""Provider 抽象基类 —— 异步接口。

所有 LLM Provider 必须继承此类并实现 async complete() 方法。
"""

from __future__ import annotations

#（ ABC = Abstract Base Class（抽象基类），就是"设计图"）
#（ abstractmethod = 抽象方法，子类必须实现这个方法，否则会报错）
from abc import ABC, abstractmethod


class BaseProvider(ABC):
    #（ ABC 表示：这个类是"设计图"，不能直接使用）
    #（ 你只能继承它，然后实现它规定的方法）
    
    #（ name: 这个 Provider 的名字，子类要覆盖这个值）
    name: str = "base"

    #（ @abstractmethod 表示：子类必须实现这个方法）
    #（ async def 表示：这是一个异步函数，需要用 await 来调用）
    @abstractmethod
    async def complete(
        self,
        messages: list[dict[str, str]],  #（ OpenAI 格式的消息列表）
        model: str,                       #（ 模型名，如 "gpt-4o"）
        **kwargs,                         #（ 其他额外参数，如 temperature）
    ) -> str:                             #（ 返回值：LLM 回复的文本）
        #（ 这个函数的作用就一句话：发消息给 LLM，等回复，把回复的文本拿出来）
        #（ 
        #（ 具体怎么发 HTTP 请求、怎么处理错误，由子类（openai.py）去实现）
        #（ 这里只规定了"输入输出"的格式）
        #（ ... 表示方法体为空，具体实现交给子类）
        """异步发送消息给 LLM，返回文本响应。

        Args:
            messages: 聊天消息列表（OpenAI 格式）。
            model: 模型标识，如 'gpt-4o'。
            **kwargs: Provider 专属参数（temperature、max_tokens 等）。

        Returns:
            LLM 的文本回复。
        """
        ...