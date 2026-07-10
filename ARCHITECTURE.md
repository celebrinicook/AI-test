# ARCHITECTURE.md — EvalHarness

## 当前架构（同步 / Sync-First）

```
CLI (Typer)
  │
  ▼
Runner.run()                        ← 同步编排，用例串行
  ├── Provider.complete()           ← 同步 HTTP 调用（openai SDK）
  │     └── @retry (tenacity)       ← 指数退避重试
  └── Evaluator.evaluate()          ← 同步评分（可能调用 judge LLM）
```

**设计决策：同步优先**
- MVP 阶段 3-5 个用例、1-2 个 Provider，同步串行无瓶颈
- 同步代码可读性高，调用链清晰——适合自上而下学习
- 所有接口已预留异步扩展点（见下文）

---

## 异步扩展点（Async Extension Points）

以下位置已设计为在未来零破坏性迁移到 `asyncio`：

### 1. Provider 接口

当前 `BaseProvider.complete()` 是同步签名：

```python
class BaseProvider(ABC):
    def complete(self, messages, model, **kwargs) -> str: ...
```

异步变体（未来添加，不影响现有 Provider）：

```python
class BaseProvider(ABC):
    def complete(self, messages, model, **kwargs) -> str: ...

    async def acomplete(self, messages, model, **kwargs) -> str:
        """Async version — override for providers backed by httpx.AsyncClient."""
        raise NotImplementedError
```

各 Provider 实现（OpenAI、Anthropic 等）只需追加 `acomplete()`：

```python
class OpenAIProvider(BaseProvider):
    async def acomplete(self, messages, model, **kwargs) -> str:
        # 使用 openai.AsyncOpenAI 或 httpx.AsyncClient
        ...
```

### 2. Runner 并发调度

当前 `Runner.run()` 串行遍历 `suite.cases`。未来只需替换为：

```python
# 当前
for case in self._suite.cases:
    cr = self._run_case(case)

# 未来（asyncio.gather）
import asyncio
async def run_async(self) -> SuiteResult:
    tasks = [self._run_case_async(case) for case in self._suite.cases]
    case_results = await asyncio.gather(*tasks)
    ...
```

- 并发度通过 `asyncio.Semaphore` 控制（默认 5）
- 每个 `_run_case_async` 内部 evaluator 串行不变（评分有顺序依赖）

### 3. Evaluator 层

Evaluator 本身不需要异步——它只是调用 judge provider 的 `complete()`。如果 provider 提供了 `acomplete()`，evaluator 通过 `inspect` 自动检测并使用异步版本：

```python
if hasattr(judge_provider, 'acomplete'):
    raw = await evaluator.aevaluate(case, actual_output)
```

---

## 迁移路线图（Migration Roadmap）

| 阶段 | 何时触发 | 改动范围 |
|------|---------|---------|
| **现在** | 3 用例，1 Provider | 同步串行 → MVP 足够 |
| **Phase 2** | Provider ≥ 3 个，或用例 ≥ 50 条 | 追加 `BaseProvider.acomplete()` + `Runner.run_async()` |
| **Phase 3** | 需要流式输出评估 | `acomplete()` 返回 `AsyncIterator[str]` |

---

## 其他架构约束

### Provider 注册（与 Evaluator 一致）

```
注册: providers/__init__.py   →   register("openai", OpenAIProvider)
查找: providers.get("openai") →   type[BaseProvider]
创建: providers.create("openai", api_key="...") → BaseProvider 实例
```

### Evaluator 注册（编译期静态）

```
注册: evaluators/__init__.py   →   register("llm-judge", LLMJudgeEvaluator)
查找: evaluators.get("llm-judge") → type[BaseEvaluator]
```

### 依赖方向

```
CLI → Engine → { Provider, Evaluator }
                 │
                 └── Registry (providers/, evaluators/)
```

- Engine 不直接 import 具体 Provider/Evaluator
- 所有具体实现通过 Registry 查找
- 新 Provider/Evaluator 只需在 `__init__.py` 中 `register()` 一行
