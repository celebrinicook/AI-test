"""IO 工具层 —— 输入/输出相关的实用函数。

本包只有工具函数，不含任何数据模型定义。
数据模型在 ../model/ 下。
"""

from .yaml_loader import load_suite

__all__ = ["load_suite"]
