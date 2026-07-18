"""配置管理 —— 所有环境变量集中定义，类型校验。

使用 pydantic-settings，支持:
  - .env 文件加载
  - 环境变量覆盖
  - 类型自动校验
  - IDE 自动补全

用法:
    from eval_harness.config import settings

    settings.openai_api_key     # → str
    settings.eval_judge_model   # → "gpt-4o"（默认值）
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class _Settings(BaseSettings):
    """全局配置，所有环境变量在此处集中定义。

    环境变量命名约定:
      - EvalHarness 内部配置: EVAL_* 前缀
      - Provider API Key: 标准 SDK 变量名（OPENAI_API_KEY / ANTHROPIC_API_KEY）
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # 允许无关环境变量存在
    )

    # ---- LLM 服务商配置 ----
    openai_api_key: str = ""
    """OpenAI API Key。对应环境变量 OPENAI_API_KEY。"""

    openai_base_url: str = ""
    """OpenAI API 基础 URL（可选，用于代理或兼容 API）。对应环境变量 OPENAI_BASE_URL。"""

    anthropic_api_key: str = ""
    """Anthropic API Key。对应环境变量 ANTHROPIC_API_KEY。"""

    # ---- EvalHarness 内部配置 ----
    eval_judge_model: str = "gpt-4o"
    """LLM-as-Judge 评审所用的默认模型。"""

    eval_default_provider: str = "openai"
    """默认 Provider 名称。"""

    eval_max_concurrency: int = 5
    """最大并发 API 调用数。"""

    eval_output_dir: str = "data/reports"
    """报告输出目录。"""


# 全局单例（通过 import 共享同一份配置）
settings = _Settings()
