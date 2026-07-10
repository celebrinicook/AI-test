# ARCHITECTURE.md — EvalHarness

## 架构（异步优先 / Async-First）

```
CLI (Typer)
  │
  ▼
asyncio.run()
  └── Runner.run()                    ← 异步编排，asyncio.gather() 并发执行用例
        ├── Provider.acomplete()       ← 异步 HTTP 调用 (AsyncOpenAI)
        │     └── @retry (tenacity)    ← 指数退避重试（原生支持 async）
        │
        └── Evaluator.evaluate()       ← 异步评分（并发调用 judge LLM）
              └── Provider.acomplete() ← 评审 LLM 也是异步
```

**设计决策：异步优先**
- 测试框架的本质是 I/O bound（等 LLM 回复），异步是正确选择
- Provider / Evaluator / Runner 全部从接口层就是 async
- 并发控制通过 `asyncio.Semaphore`（默认上限 5，可通过 `--concurrency` 调整）
- CLI 入口用 `asyncio.run()` 桥接同步世界

---

## 依赖方向

```
CLI → Engine → { Provider, Evaluator }
                 │
                 └── Registry (providers/__, evaluators/__)
```

- Engine 不直接 import 具体 Provider/Evaluator
- 所有具体实现通过 Registry 查找 + 实例化
- 新 Provider/Evaluator 只需在 `__init__.py` 中 `register()` 一行

---

## 目录职责

| 包 | 职责 | 只含 |
|----|------|------|
| `model/` | 数据结构定义 | Pydantic models |
| `io/` | 输入/输出工具 | 文件读写函数 |
| `engine/` | 编排调度 | Runner（异步） |
| `providers/` | LLM 适配器 + 注册表 | 异步 API 封装 |
| `evaluators/` | 评委 + 注册表 | 异步评分逻辑 |
| `report/` | 报告生成 | Markdown / JSON |
| `cli/` | 命令行入口 | Typer 命令 |

---

## 扩展指南

### 新增 Provider（如 Anthropic）
1. 创建 `providers/anthropic.py`，继承 `BaseProvider`，实现 `async complete()`
2. 在 `providers/__init__.py` 底部加一行 `register("anthropic", AnthropicProvider)`
3. YAML 中即可用 `provider: anthropic`

### 新增 Evaluator（如 安全检测）
1. 创建 `evaluators/safety/check.py`，继承 `BaseEvaluator`，实现 `async evaluate()`
2. 在 `evaluators/__init__.py` 底部加一行 `register("safety-check", SafetyCheckEvaluator)`
3. YAML 中即可用 `type: safety-check`

### 不需要改的地方
- engine/runner.py — 新 Provider/Evaluator 通过 Registry 自动发现，无需改动
- CLI — 无需改动
- model/ — 除非新结构需要新字段，否则不改
