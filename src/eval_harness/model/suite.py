"""数据模型：测试套件和测试用例的结构定义。

包含:
  - Message: 一条聊天消息
  - TestInput: 发给 LLM 的输入
  - EvaluatorConfig: 评委配置
  - TestCase: 单个测试用例
  - TestSuite: 一组测试用例
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Message(BaseModel):
    """一条聊天消息，OpenAI 格式。"""

    role: str = Field(description="角色: system / user / assistant / tool")
    content: str = Field(description="消息正文")


class TestInput(BaseModel):
    """发给被测 LLM 的输入。

    支持三种内容来源:
      - messages: 多轮对话
      - system: 系统提示词
      - context_docs: RAG 检索到的参考文档
    """

    __test__ = False

    messages: list[Message] = Field(
        default_factory=list,
        description="发送给 LLM 的对话消息",
    )
    system: str | None = Field(
        default=None,
        description="系统提示词（如有，会被拼到消息列表最前面）",
    )
    context_docs: list[str] = Field(
        default_factory=list,
        description="RAG 检索出的参考文档",
    )

    def to_openai_messages(self) -> list[dict[str, str]]:
        """转为 OpenAI chat.completions.create 接受的格式。"""
        result: list[dict[str, str]] = []
        if self.system:
            result.append({"role": "system", "content": self.system})
        for msg in self.messages:
            result.append({"role": msg.role, "content": msg.content})
        return result


class EvaluatorConfig(BaseModel):
    """测试用例中对一个评委（evaluator）的配置。"""

    type: str = Field(description="评委标识，如 'llm-judge'")
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="评委专属参数",
    )
    threshold: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="及格线（0.0~1.0），低于此分数判定为 FAIL",
    )


class TestCase(BaseModel):
    """一个测试用例：输入 + 期望标准 + 评委配置。

    这就是 YAML 中 cases: 列表的每一项。
    """

    __test__ = False

    name: str = Field(description="用例名称（人类可读）")
    input: TestInput = Field(description="发给被测 LLM 的输入")
    expected: str = Field(
        default="",
        description="期望输出描述（供评委打分时参考）",
    )
    evaluators: list[EvaluatorConfig] = Field(
        default_factory=list,
        description="评委列表 —— 每个评委独立打分",
    )


class TestSuite(BaseModel):
    """一组测试用例，针对同一个模型/Provider。

    这就是 YAML 文件的顶层结构。
    """

    __test__ = False

    name: str = Field(description="套件名称")
    description: str = Field(default="", description="可选描述")
    model: str = Field(description="被测 LLM 型号，如 'gpt-4o'")
    provider: str = Field(default="openai", description="Provider 名称，如 'openai'")
    cases: list[TestCase] = Field(
        default_factory=list,
        description="测试用例列表",
    )
