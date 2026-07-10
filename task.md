# EvalHarness 企业级骨架成熟度评估

> 评估时间：2026-07-10  
> 评估对象：MVP 重构后骨架（已含 provider 注册表、tenacity 重试、pytest 测试、ARCHITECTURE.md）

---

## ✅ 已完成 / 已达企业级

| # | 维度 | 实现 |
|---|------|------|
| 1 | Pydantic v2 数据模型 + Field 校验 | `testcase/suite.py` — TestCase / TestSuite / EvalResult |
| 2 | 编译期静态注册表 | `evaluators/__init__.py` + `providers/__init__.py` — 非运行时扫描 |
| 3 | ABC 抽象基类 | `BaseEvaluator` / `BaseProvider` — 开闭原则 |
| 4 | Provider 重试机制 | `tenacity` 指数退避 — RateLimit / Timeout / 5xx |
| 5 | 单元测试 | `tests/` — loader / suite / registry 全覆盖 |
| 6 | 架构文档 | `ARCHITECTURE.md` — 同步优先 + 异步扩展点 |
| 7 | CLI (Typer + Rich) | `cli/` — run / list 子命令 |
| 8 | Markdown 报告 | `report/markdown.py` — 版本可控 |
| 9 | 工程规范 | ruff + mypy strict + pytest + pyproject.toml |

---

## ⚠️ 待补充 — 短期（影响生产可用性）

这些是**企业级最低门槛**，缺少任一项都不能称为 "production-ready"。

| # | 优先级 | 维度 | 问题 | 建议方案 |
|---|--------|------|------|---------|
| 1 | 🔴 P0 | Logger 体系 | CLI 层 `console.print()` 不可追踪；Runner 用了 `logging` 但无配置 | 引入 `logging.conf` 或在 `cli/main.py` 顶层 `logging.basicConfig()`，输出到 stdout + 文件 |
| 2 | 🔴 P0 | 配置管理 | `os.getenv` 散落各处，无统一入口 | 引入 `pydantic-settings` → `config/settings.py`，所有 env 一次定义、类型校验 |
| 3 | 🟡 P1 | 异步并发 | `runner.py` 串行 `for` 循环，N 个 case 线性累积延迟 | 按 `ARCHITECTURE.md` 路线图 → 先追加 `BaseProvider.acomplete()` → 再 `Runner.run_async()` + `asyncio.Semaphore` |
| 4 | 🟡 P1 | JUnit XML / JSON 报告 | 仅 Markdown，CI 系统（Jenkins/GitLab）无法解析 | `report/junit.py` 生成 JUnit XML |
| 5 | 🟡 P1 | Dry-run 模式 | 无法校验 suite YAML 合法性而不实际调用 LLM | CLI 加 `--dry-run` flag → 只走 `load_suite()` + schema 校验 |
| 6 | 🟡 P1 | 清理死代码 | `litellm.py` 散落根目录，不属于任何模块 | 删除或移至 `providers/litellm_provider.py` |
| 7 | 🟡 P1 | 模块完整性 | `testcase/__init__.py` 缺失 | 补充空 `__init__.py` + 导出核心符号 |

---

## 📋 待补充 — 中期（影响可观测性 & CI 成熟度）

| # | 优先级 | 维度 | 问题 | 建议方案 |
|---|--------|------|------|---------|
| 8 | 🟢 P2 | Token/延迟/成本追踪 | 无法统计每次评测的资源消耗 | `observability/metrics.py` — 记录 prompt_tokens / completion_tokens / latency_ms / cost_usd |
| 9 | 🟢 P2 | 缓存层 | 相同输入多次调用 LLM（如 judge 反复评同一输出） | `cache/` — diskcache 或 sqlite，按键 (model, messages_hash) 缓存 |
| 10 | 🟢 P2 | 评测器并行 | case 内多个 evaluator 也是串行 | evaluator 注册表加 `async evaluate()`，runner 内部 `asyncio.gather` |
| 11 | 🟢 P2 | YAML Schema 生成 | IDE 无法对 suite YAML 自动补全 | `scripts/generate_schema.py` → 输出 JSON Schema 到 `docs/suite-schema.json` |
| 12 | 🟢 P2 | pre-commit hooks | 依赖已装但未配置 | `.pre-commit-config.yaml` — ruff + mypy + pytest |

---

## 🔮 待补充 — 长期（影响生态 & 扩展性）

| # | 优先级 | 维度 | 问题 | 建议方案 |
|---|--------|------|------|---------|
| 13 | ⚪ P3 | 依赖注入容器 | Runner 中 evaluator 用 `inspect.signature` 反射注入 judge_provider，是 code smell | 引入 `dependency-injector` 或轻量 DI，Evaluator 声明依赖 → 容器注入 |
| 14 | ⚪ P3 | Plugin 系统 | 新增 Evaluator/Provider 需改源码 + 注册 | `pluggy` 或 `entry_points` — 外部 pip 包可注册 |
| 15 | ⚪ P3 | 流式评测 | 仅支持完整输出评分，不支持 streaming 实时评估 | `acomplete()` 返回 `AsyncIterator[str]`，evaluator 逐 chunk 评分 |
| 16 | ⚪ P3 | Dashboard / Web UI | 仅有 CLI，非技术用户不可用 | FastAPI + React — 可视化 suite 运行历史和趋势 |
| 17 | ⚪ P3 | 多语言测试用例 | YAML 仅支持文本，多模态（图片/音频）不支持 | `TestInput` 扩展 `attachments: list[Attachment]` |
| 18 | ⚪ P3 | CI 集成模板 | 用户需自行写 CI 配置 | 提供 `.github/workflows/eval.yml` + `.gitlab-ci.yml` 模板 |

---

## 📊 总结

| 级别 | 数量 | 说明 |
|------|------|------|
| ✅ 已达标 | 9 项 | MVP 骨架核心能力 |
| 🔴 P0 必须补 | 2 项 | Logger 体系 + 配置管理 |
| 🟡 P1 建议补 | 5 项 | 异步 / JUnit / Dry-run / 死代码清理 / 模块完整性 |
| 🟢 P2 可暂缓 | 5 项 | 可观测性 / 缓存 / Schema |
| ⚪ P3 远期 | 6 项 | 插件系统 / Web UI / 多模态 |

**当前建议：** 先补 P0 + P1 的 7 项，即可达到 "企业级基础骨架" 标准。