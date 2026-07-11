#（============================================================================
#（  model/suite.py  ——  数据模型第一弹：定义"输入"长什么样
#（  
#（  本文件是整个项目的最底层。它只做一件事：用 Pydantic 定义 5 个"数据格式"。
#（  Pydantic 的作用：你规定好格式后，它会自动检查数据对不对、自动转类型。
#（  
#（  为什么需要这个文件？
#（    因为整个项目都在处理"测试用例"这个数据。
#（    如果你不先定义好"测试用例长什么样"，所有代码都会乱套。
#（    就像盖房子要先画图纸——model/ 就是图纸。
#（  
#（  谁依赖这个文件？
#（    几乎所有人！io/yaml_loader.py、engine/runner.py、evaluators/ 都 import 这里。
#（    所以它就是地基。
#（============================================================================）

"""数据模型：测试套件和测试用例的结构定义。

包含:
  - Message: 一条聊天消息
  - TestInput: 发给 LLM 的输入
  - EvaluatorConfig: 评委配置
  - TestCase: 单个测试用例
  - TestSuite: 一组测试用例
"""

#（ __future__ 是 Python 的"时间旅行"功能：让你用未来版本的语法）
from __future__ import annotations

#（ BaseModel 是 Pydantic 的"基类"，只要继承它，你的类就有了自动校验能力）
#（ Field 是用来给每个字段加说明和规则的）
from pydantic import BaseModel, Field


#（============================================================================
#（ 以下 5 个类，每一个都对应 YAML 文件中的一小块数据。
#（ 你可以打开 data/datasets/sample/chatbot-quality.yaml 对照着看。
#（============================================================================）

class Message(BaseModel):
    #（ 最基础的数据单元：一条聊天消息。
    #（ 在 ChatGPT 里，每条消息都有"谁说的"和"说了什么"。
    #（ 这里一模一样——role = 角色，content = 内容。
    #）
    
    #（ role: 这条消息是谁发的。只能是 system/user/assistant/tool 这四种之一）
    #（ description 只是说明，没有强制校验——但读代码的人一眼就能明白）
    role: str = Field(description="角色: system / user / assistant / tool")
    
    #（ content: 消息的正文。就是"你好"、"1+1=?" 这些实际文本）
    content: str = Field(description="消息正文")


class TestInput(BaseModel):
    #（ 这是"发给被测 LLM 的完整输入"。
    #（ 一个 LLM 的输入不只是 "你好" 这句话，还可能包括：
    #（   - 多轮对话历史（messages）
    #（   - 系统提示词（system）—— 角色设定
    #（   - 参考文档（context_docs）—— RAG 检索出来的资料
    #（ 
    #（ 为什么要有这个类？
    #（   因为 YAML 里的 input: 可以是简单的一行字，也可以是复杂的多轮对话。
    #（   这个类把所有情况统一成一个格式，后面所有代码都只需要处理这一个格式。
    #）

    #（ __test__ = False 是告诉 pytest："我不是测试类，别收集我"）
    #（ 因为类名以 Test 开头，pytest 会误以为它是测试代码）
    __test__ = False

    #（ messages: 聊天消息列表。比如你问了两句话，就有两条消息）
    #（ default_factory=list 的意思是：如果你没提供这个字段，默认给个空列表）
    messages: list[Message] = Field(
        default_factory=list,
        description="发送给 LLM 的对话消息",
    )
    
    #（ system: 系统提示词，比如"你是一个乐于助人的助手"）
    #（ str | None 表示：这个字段可以有字符串，也可以不提供（None））
    system: str | None = Field(
        default=None,
        description="系统提示词（如有，会被拼到消息列表最前面）",
    )
    
    #（ context_docs: RAG 检索出来的参考文档）
    #（ 比如你问"公司年报说了什么"，系统先检索到几段文档，然后连问题一起发给 LLM）
    #（ 这些文档就放在 context_docs 里）
    context_docs: list[str] = Field(
        default_factory=list,
        description="RAG 检索出的参考文档",
    )

    #（ to_openai_messages(): 把我们的数据格式转成 OpenAI API 需要的格式）
    #（ OpenAI API 要求消息格式是 [{"role": "user", "content": "你好"}, ...]）
    #（ 这个函数就是做这个转换的——因为后面 engine/runner.py 要调用它）
    def to_openai_messages(self) -> list[dict[str, str]]:
        #（ 创建一个空列表来装转换后的消息）
        result: list[dict[str, str]] = []
        
        #（ 如果有 system 提示词，把它作为第一条消息）
        if self.system:
            result.append({"role": "system", "content": self.system})
        
        #（ 把所有 messages 也加进去）
        for msg in self.messages:
            result.append({"role": msg.role, "content": msg.content})
        
        #（ 返回最终的列表，比如：）
        #（ [{"role": "system", "content": "你是个助手"}, {"role": "user", "content": "你好"}]）
        return result


class EvaluatorConfig(BaseModel):
    #（ 这是对"一个评委"的配置。
    #（ 一个用例可以有多个评委，比如一个评"准确性"，一个评"友好度"。
    #（ 每个评委需要知道三件事：用哪个评委（type）、参数（params）、及格线（threshold）。
    #）

    #（ type: 评委的名字。比如 "llm-judge"）
    #（ 这里写的名字必须和 evaluators/__init__.py 里注册的名字一致）
    type: str = Field(description="评委标识，如 'llm-judge'")
    
    #（ params: 评委的专属参数。有的评委可能需要额外配置，放这里）
    params: dict = Field(
        default_factory=dict,
        description="评委专属参数",
    )
    
    #（ threshold: 及格线。0.0~1.0 之间的数）
    #（ 比如 threshold=0.5，得分 >=0.5 就算通过，<0.5 就算失败）
    #（ ge=0.0 表示"必须 >= 0.0"，le=1.0 表示"必须 <= 1.0"）
    #（ 如果 YAML 里写了 threshold=2.0，Pydantic 会自动报错——这就是数据校验的好处）
    threshold: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="及格线（0.0~1.0），低于此分数判定为 FAIL",
    )


class TestCase(BaseModel):
    #（ 一个测试用例 = 输入 + 期望标准 + 评委列表。
    #（ 这就是 YAML 中 cases: 列表里的每一项。
    #（ 
    #（ 为什么要有这个类？
    #（   因为一个"测试"完整包含三要素：
    #（     1. 你问什么（input）
    #（     2. 你期望什么回答（expected）  
    #（     3. 谁来判断（evaluators）
    #）

    __test__ = False

    #（ name: 用例的名字，比如"礼貌性测试"、"知识准确性"）
    name: str = Field(description="用例名称（人类可读）")
    
    #（ input: 发给被测 LLM 的输入——就是上面的 TestInput 类）
    input: TestInput = Field(description="发给被测 LLM 的输入")
    
    #（ expected: 期望输出。不是让你写具体文本，而是描述"应该怎样"）
    #（ 比如 "回答应该礼貌友好"、"应该给出正确答案 42"）
    #（ 这个描述会被评委拿来当评分标准）
    expected: str = Field(
        default="",
        description="期望输出描述（供评委打分时参考）",
    )
    
    #（ evaluators: 这个用例要用哪些评委来打分）
    #（ 每个评委是一个 EvaluatorConfig，可以配置多个评委）
    evaluators: list[EvaluatorConfig] = Field(
        default_factory=list,
        description="评委列表 —— 每个评委独立打分",
    )


class TestSuite(BaseModel):
    #（ 一组测试用例的集合，也是 YAML 文件的顶层结构。
    #（ 
    #（ 一个 TestSuite 告诉你三件事：
    #（   1. 要测哪个模型（model: "gpt-4o"）
    #（   2. 用哪个 Provider（provider: "openai"）
    #（   3. 哪些测试用例（cases: [...]）
    #）

    __test__ = False

    #（ name: 套件的名字。比如 "聊天机器人质量评测"）
    name: str = Field(description="套件名称")
    
    #（ description: 可选的描述，你可以在 YAML 里写一段话说明这个套件的目的）
    description: str = Field(default="", description="可选描述")
    
    #（ model: 被测 LLM 的型号。比如 "gpt-4o"、"claude-3-opus"）
    #（ 这个值会传给 Provider 的 complete() 方法）
    model: str = Field(description="被测 LLM 型号，如 'gpt-4o'")
    
    #（ provider: 用哪个 Provider 来调 LLM。默认 "openai"）
    #（ 这个值会传给 providers/__init__.py 的 create() 函数）
    #（ 如果你加了 AnthropicProvider，这里就可以写 "anthropic"）
    provider: str = Field(default="openai", description="Provider 名称，如 'openai'")
    
    #（ cases: 测试用例列表。这就是 YAML 文件里 cases: 下面的每一项）
    cases: list[TestCase] = Field(
        default_factory=list,
        description="测试用例列表",
    )