# EvalHarness

Enterprise-grade LLM application evaluation framework.

**Status:** MVP — under active development.

## Quick Start

```bash
pip install -e .
export OPENAI_API_KEY="sk-..."
eval-harness run data/datasets/sample/chatbot-quality.yaml
```

## Features

- YAML-based declarative test case definition
- LLM-as-a-Judge evaluator (G-Eval style)
- Markdown report generation
- Compile-time static evaluator registry
- Multi-provider architecture (OpenAI, more coming)

## Architecture

```
TestSuite (YAML) → Runner → Provider (LLM under test) → Evaluator → Report (Markdown)
```

## License

MIT
