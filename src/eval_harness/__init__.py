"""EvalHarness — 企业级 LLM 应用质量评估框架。

设计理念：
  人类写 YAML（描述"测什么"），框架自动跑（engine 调度 → provider 调 LLM → evaluator 评分 → report 出报告）。
  所有代码零手写，遵循 agent-first 开发原则。
"""

__version__ = "0.1.0"
