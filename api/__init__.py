"""
API模块
提供REST API服务
"""

try:
    from .main import app
except ImportError:
    # 如果导入失败，创建一个占位符
    app = None

__all__ = ['app']
