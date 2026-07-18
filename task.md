# EvalHarness 企业级骨架成熟度评估

> 评估时间：2026-07-18  
> 评估对象：异步重构 + Dry-run + 多 Evaluator + Pre-commit 完善后骨架

---

## ✅ 已达标

| # | 维度 | 实现 |
|---|------|------|
| 1 | Pydantic v2 数据模型 + Field 校验 | `model/suite.py` + `model/result.py` — TestCase / TestSuite / EvalResult |
| 2 | 编译期静态注册表 | `evaluators/__init__.py` + `providers/__init__.py` — 非运行时扫描 |
| 3 | ABC 抽象基类 | `BaseEvaluator` / `BaseProvider` — 开闭原则 |
| 4 | Provider 重试机制 | `tenacity` 指数退避 3 次 — RateLimit / Timeout / 5xx |
| 5 | 异步架构 | `asyncio.gather` + `asyncio.Semaphore(5)` — 用例间并发 + 评委间并发 |
| 6 | Dry-run 模式 | CLI `--dry-run` — 只校验 YAML 合法性不调 API；Runner 内部也支持 |
| 7 | 进度条 | Rich Progress — 终端实时进度 + 用例名 + 分数 |
| 8 | 单元测试 | `tests/` — loader / suite / registry 全覆盖 |
| 9 | 架构文档 | `ARCHITECTURE.md` — 异步并发模型 + 扩展点 |
| 10 | CLI (Typer + Rich) | `cli/` — run / list 子命令 + `--dry-run` / `--concurrency` / `--judge-model` |
| 11 | Markdown 报告 | `report/markdown.py` — Git 版本化 |
| 12 | 工程规范 | ruff + mypy strict + pytest + pre-commit hooks |
| 13 | 多 Evaluator | llm-judge / faithfulness / json-validator — 3 个评委 |
| 14 | 模块命名清晰 | `model/`（数据）+ `io/`（加载）— 不再是混淆的 `testcase/` |

---

## 🔴 待补充 — P0（影响生产可用性）

| # | 维度 | 问题 | 建议方案 |
|---|------|------|---------|
| 1 | 配置管理 | `os.getenv("OPENAI_API_KEY")` 散落在 `providers/openai.py` 中。加 Anthropic 后 env 分散在多个文件 | `pydantic-settings` → `config/settings.py`，所有 env 一次定义、类型校验 |

---

## 🟡 待补充 — P1（影响 CI 集成 & 专业度）

| # | 维度 | 问题 | 建议方案 |
|---|------|------|---------|
| 2 | JUnit XML 报告 | 仅 Markdown。Jenkins / GitLab CI 需要 JUnit XML 解析失败用例 | `report/junit.py` — SuiteResult → JUnit XML |
| 3 | 清理死代码 | `litellm.py` 散落根目录 | 删除或移至 `scripts/` |

---

## 🟢 待补充 — P2（影响可观测性 & 效率）

| # | 维度 | 问题 | 建议方案 |
|---|------|------|---------|
| 4 | Token / 延迟 / 成本追踪 | 跑完只知道分数，不知道花了多少钱、慢在哪 | `observability/metrics.py` — prompt_tokens / completion_tokens / latency_ms / cost_usd |
| 5 | 缓存层 | 重复跑相同输入反复调 LLM（尤其 judge 评委） | `cache/disk_cache.py` — diskcache，按键 (model, messages_hash) 缓存 |
| 6 | YAML Schema 生成 | 写 YAML 时 IDE 无自动补全和字段校验 | `scripts/generate_schema.py` — Pydantic → JSON Schema |

---

## ⚪ 待补充 — P3（远期扩展）

| # | 维度 | 问题 | 建议方案 |
|---|------|------|---------|
| 7 | 评测历史趋势 | 每次跑覆盖上次，无法对比 | SQLite 存储历史 SuiteResult，支持趋势对比 |
| 8 | 多套件并发 | 一次只能跑一个 YAML | CLI 支持 `eval-harness run suite1.yaml suite2.yaml` |
| 9 | CI 模板 | 用户需自行写 CI 配置 | `.github/workflows/eval.yml` + GitLab CI 模板 |
| 10 | JSON 结果输出 | `--output-format json` 供程序消费 | `report/json_report.py` |

---

## 📊 总结

| 级别 | 数量 | 说明 |
|------|------|------|
| ✅ 已达标 | 14 项 | 骨架完善 |
| 🔴 P0 | 1 项 | 配置管理 |
| 🟡 P1 | 2 项 | JUnit + 死代码 |
| 🟢 P2 | 3 项 | 可观测 / 缓存 / Schema |
| ⚪ P3 | 4 项 | 历史 / 多套件 / CI 模板 / JSON 输出 |

**当前建议：** 补 P0（配置管理）即可达到企业级生产可用。P1+ 按需逐步补。