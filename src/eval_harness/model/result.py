#（============================================================================
#（  model/result.py  ——  数据模型第二弹：定义"输出/结果"长什么样
#（  
#（  suite.py 定义了"输入"（测试用例）的数据结构，
#（  本文件定义了"输出"（测试结果）的数据结构。
#（  
#（  为什么需要专门定义结果？
#（    因为评测完成后，你需要一份格式化的"成绩单"。
#（    这份成绩单需要包含：每个评委给了多少分、总体是否通过、理由是什么。
#（    如果不在代码里先定义好成绩单的格式，后面生成报告时就会很混乱。
#（  
#（  谁依赖这个文件？
#（    engine/runner.py  —— 执行完评测后，用这些类来装结果
#（    report/markdown.py —— 读取这些类的数据，生成 .md 报告
#（============================================================================）

"""数据模型：测试执行结果。

包含:
  - EvalResult: 单个评委对单个用例的评分结果
  - CaseResult: 单个用例的完整执行结果
  - SuiteResult: 整个测试套件的执行结果
"""

from __future__ import annotations

from pydantic import BaseModel, Field

#（ 导入 suite.py 里的 TestInput，因为 CaseResult 需要记录"原始输入"）
from .suite import TestInput


class EvalResult(BaseModel):
    #（ 这是"一个评委给一个用例打的分"。
    #（ 
    #（ 一个用例可能有多个评委，比如：
    #（   - 评委A（准确性）给 0.9 分，通过
    #（   - 评委B（友好度）给 0.3 分，未通过
    #（ 每个评委的打分就是一个 EvalResult。
    #）

    #（ evaluator_type: 哪个评委打的。比如 "llm-judge"、"exact-match"）
    evaluator_type: str = Field(description="哪个评委产生的这个结果")
    
    #（ score: 分数。0.0~1.0，越高越好）
    score: float = Field(description="分数 0.0~1.0")
    
    #（ passed: 是否通过。score >= threshold 就是 True）
    passed: bool = Field(description="是否达到及格线")
    
    #（ threshold: 这次评判用的及格线。记录在这里方便回溯）
    threshold: float = Field(description="本次评判的及格线")
    
    #（ reason: 评委给的评分理由。比如"回答准确但不够详细"）
    reason: str = Field(default="", description="评分理由（人类可读）")
    
    #（ details: 评委的附加数据。比如评审 LLM 返回的原始 JSON、prompt 内容等）
    #（ 这些数据通常不会在报告中展示，但调试时很有用）
    details: dict = Field(
        default_factory=dict,
        description="评委专属的附加数据（如原始 prompt、judge 回复）",
    )


class CaseResult(BaseModel):
    #（ 这是"一个用例的完整执行结果"。
    #（ 
    #（ 一个用例跑完后，你需要知道：
    #（   1. 这个用例叫什么名字（case_name）
    #（   2. 当初问了什么（input）—— 记录原始输入，方便回过头来看
    #（   3. 被测 LLM 实际回答了啥（actual_output）
    #（   4. 所有评委给了什么分（eval_results）
    #（   5. 最终是否通过（passed）
    #）

    #（ case_name: 用例名称，就是 YAML 里 name 字段的值）
    case_name: str = Field(description="用例名称")
    
    #（ input: 原始输入。保存一份是为了以后复盘"当初问了什么"）
    input: TestInput = Field(description="原始输入（方便回溯）")
    
    #（ actual_output: 被测 LLM 的实际输出文本）
    #（ 这是整个评测的核心数据——你把问题发给 LLM，它回复了什么）
    actual_output: str = Field(description="被测 LLM 的原始输出")
    
    #（ eval_results: 所有评委的打分列表）
    #（ 每个元素是一个 EvalResult，记录了哪个评委给了多少分）
    eval_results: list[EvalResult] = Field(default_factory=list, description="各评委打分")
    
    #（ passed: 这个用例是否通过）
    #（ 规则：所有评委都通过（passed=True）才算通过，一个评委不通过就算整个用例不通过）
    passed: bool = Field(
        default=False,
        description="所有评委都通过才算 PASS",
    )

    #（ overall_score: 所有评委的平均分）
    #（ @property 的意思是：这个像一个属性一样用，但实际上是个函数计算结果）
    #（ 比如 cr.overall_score 就会自动计算平均分，不需要专门调一个函数）
    @property
    def overall_score(self) -> float:
        """所有评委的平均分；没有评委时返回 0.0。"""
        #（ 如果没有评委打分，返回 0.0）
        if not self.eval_results:
            return 0.0
        #（ 所有分数加起来，除以评委数量）
        return sum(r.score for r in self.eval_results) / len(self.eval_results)


class SuiteResult(BaseModel):
    #（ 这是"整个测试套件的执行结果"。
    #（ 
    #（ 一个套件跑完后，你需要一个汇总：
    #（   - 套件叫什么名字
    #（   - 测的是哪个模型
    #（   - 每个用例的结果是什么
    #（   - 总体分数、通过率
    #）

    suite_name: str = Field(description="套件名称")
    model: str = Field(description="被测模型")
    provider: str = Field(description="Provider 名称")
    
    #（ case_results: 所有用例的执行结果列表）
    case_results: list[CaseResult] = Field(default_factory=list, description="各用例结果")

    #（ overall_score: 总分 = 所有用例分数的平均值）
    @property
    def overall_score(self) -> float:
        if not self.case_results:
            return 0.0
        return sum(c.overall_score for c in self.case_results) / len(self.case_results)

    #（ passed_count: 通过的用例数）
    @property
    def passed_count(self) -> int:
        return sum(1 for c in self.case_results if c.passed)

    #（ total_count: 总用例数）
    @property
    def total_count(self) -> int:
        return len(self.case_results)

    #（ pass_rate: 通过率，比如 3/5 = 0.6）
    @property
    def pass_rate(self) -> float:
        if not self.case_results:
            return 0.0
        return self.passed_count / self.total_count