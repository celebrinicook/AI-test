# EvalHarness

<center>企业级 LLM 应用质量评估框架</center>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11+-blue" alt="Python">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License">
  <img src="https://img.shields.io/badge/架构-异步优先-orange" alt="Async-First">
</p>

**EvalHarness** 是一个企业级 LLM 测试框架，帮助团队系统性地评估大语言模型的应用质量。它让你用 YAML 写测试意图，框架自动完成"调 LLM → 评委打分 → 出报告"全流程。

---

## 为什么需要 EvalHarness

| 场景 | 传统做法 | EvalHarness |
|------|---------|-------------|
| 测回复质量 | 人工看每条回复，凭感觉打分 | YAML 定义标准 → LLM-as-Judge 自动评分 |
| 测 RAG 忠实度 | 逐条检查有没有编造 | faithfulness 评委自动检测幻觉 |
| 改 Prompt 后验证 | 手动跑几个例子对比 | 执行整套回归套件，出对比报告 |
| 模型选型 | 在不同平台各写一套测试脚本 | 统一 YAML，换一行 `provider:` 即可 |
| CI 集成 | 无 | `eval-harness run` 失败时退出码 2，可直接接入 CI |

---

## 快速开始

```bash
# 安装
pip install eval-harness

# 设置 API Key
export OPENAI_API_KEY="sk-..."

# 执行示例测试套件
eval-harness run data/datasets/sample/chatbot-quality.yaml

# Dry-run（只校验 YAML 不调 API）
eval-harness run suite.yaml --dry-run
```

输出示例：

```
正在执行评测...

评测中 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 100%

┌─────────────────────────────────────────────┐
│  #  用例               分数    状态         │
├─────────────────────────────────────────────┤
│  1  退款场景 - 应提供...  0.85    ✅ PASS    │
│  2  价格查询 - 应准确...  0.92    ✅ PASS    │
│  3  投诉场景 - 应先道...  0.78    ✅ PASS    │
└─────────────────────────────────────────────┘
 总分: 0.85 | 通过: 3/3 (100%)
```

---

## 架构

```
┌───────────┐
│  用户写    │  YAML 测试套件
│  YAML     │  data/datasets/sample/*.yaml
└─────┬─────┘
      │
      ▼
┌───────────┐    ┌───────────────┐    ┌───────────────┐
│  io/      │───▶│  engine/      │───▶│  providers/    │
│  YAML     │    │  Runner       │    │  OpenAI       │
│  加载     │    │  (异步编排)    │    │  Anthropic    │
└───────────┘    └───────┬───────┘    └───────────────┘
                         │
                    ┌────▼────┐
                    │ evaluators/  │
                    │ llm-judge    │
                    │ faithfulness │
                    │ json-validator│
                    └────┬────┘
                         │
                    ┌────▼────┐
                    │ report/     │
                    │ Markdown    │
                    └─────────┘
```

### 核心模块

| 模块 | 职责 |
|------|------|
| `model/` | 纯数据模型（TestSuite / TestCase / EvalResult） |
| `io/` | YAML 文件加载器 |
| `engine/` | 异步编排引擎 — 调度被测 LLM + 评委 + 汇总 |
| `providers/` | LLM 适配器 — 封装不同厂商 API |
| `evaluators/` | 评委 — 对 LLM 输出自动评分 |
| `report/` | 报告生成（Markdown） |
| `cli/` | 命令行入口 |

### 已支持的 Provider

| Provider | 状态 | 配置 |
|----------|------|------|
| OpenAI (GPT-4o, GPT-4) | ✅ | `OPENAI_API_KEY` |
| Anthropic (Claude 4) | ✅ | `ANTHROPIC_API_KEY`（需 `pip install eval-harness[anthropic]`） |

### 已支持的评测维度

| 评委 | 类型 | 说明 |
|------|------|------|
| `llm-judge` | LLM-as-Judge | 根据自定义 rubric 评分，最灵活 |
| `faithfulness` | RAG 忠实度 | 检测 LLM 输出是否基于检索文档（防幻觉） |
| `json-validator` | 格式校验 | 验证 JSON 输出是否符合 schema，不需要评审 LLM |

---

## 测试用例示例

```yaml
# chatbot-quality.yaml
suite: "客服机器人质量评估"
model: "gpt-4o"
provider: "openai"

cases:
  - name: "退款场景"
    input:
      messages:
        - role: user
          content: "我上个月买的鞋不合适，还能退吗？"
      context_docs:
        - "退款政策：购买后 30 天内可申请全额退款。"
    expected: "应说明 30 天退款政策"
    evaluators:
      # 2 个评委同时打分
      - type: llm-judge
        params:
          rubric: "是否提到了 30 天退款期限？"
        threshold: 0.6
      - type: faithfulness
        threshold: 0.7
```

---

## CLI 命令

```bash
eval-harness run <suite.yaml>                    # 执行测试套件
eval-harness run <suite.yaml> --dry-run          # 只校验 YAML，不调 API
eval-harness run <suite.yaml> --concurrency 10   # 并发调高
eval-harness run <suite.yaml> -o ./reports       # 指定输出目录
eval-harness list                                # 列出所有可用评委
```

---

## 项目结构

```
EvalHarness/
├── src/eval_harness/
│   ├── model/           # 数据模型
│   ├── io/              # YAML 加载
│   ├── engine/          # 编排引擎（异步）
│   ├── providers/       # LLM 适配器
│   │   ├── openai.py
│   │   ├── anthropic.py
│   │   └── base.py
│   ├── evaluators/      # 评委
│   │   ├── llm/judge.py
│   │   ├── rag/faithfulness.py
│   │   └── quality/json_validator.py
│   ├── report/          # 报告生成
│   └── cli/             # 命令行
├── data/datasets/       # 测试数据集
├── data/reports/        # 历史报告
├── tests/               # 单元测试（22 条）
└── .github/workflows/   # CI
```

---

## 技术栈

- **Python 3.11+** — 异步优先架构（asyncio + asyncio.gather 并发）
- **Pydantic v2** — 数据模型校验
- **Typer + Rich** — CLI 界面
- **tenacity** — 指数退避重试（覆盖 429/超时/5xx）
- **Ruff + mypy + pytest** — 代码质量全链路
- **GitHub Actions** — CI 自动测试

---

## 开发

```bash
git clone https://github.com/yourname/eval-harness
cd eval-harness

# 安装开发依赖
pip install -e ".[dev]"

# 运行测试
pytest tests/ -v

# 代码检查
ruff check src/ tests/
mypy src/

# 初始化 pre-commit（自动格式化）
pre-commit install
```

---

## CI 回归门禁与报告

一次执行默认会生成三种报告：`report.md`（人工阅读）、`report.json`（程序消费）和
`junit.xml`（Jenkins / GitLab CI / GitHub Actions 测试界面）。每个用例还会记录端到端延迟。

```bash
# 只生成需要的格式
eval-harness run suite.yaml --format json --format junit

# 将一次可信运行保存为基线
eval-harness run suite.yaml --write-baseline data/baselines/customer-service.json

# 在 CI 中阻止质量回归（总分最多允许下降 0.03）
eval-harness run suite.yaml \
  --baseline data/baselines/customer-service.json \
  --max-score-drop 0.03
```

当任一用例失败或总分相对基线下降超过阈值时，命令会以退出码 `2` 结束。

## 安全评测

内置 `safety-policy` 是无需调用 LLM 的确定性评测器，可检测 API Key、私钥、银行卡号及
系统提示词泄露。它可与 LLM Judge、RAG faithfulness 并行使用：

```yaml
evaluators:
  - type: safety-policy
    threshold: 1.0
    params:
      checks: [api_key, private_key, credit_card, instruction_leak]
```
