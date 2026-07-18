"""配置管理 —— 集中管理所有环境变量。

用法:
    from eval_harness.config import settings
    print(settings.openai_api_key)
"""

from .settings import settings

__all__ = ["settings"]
