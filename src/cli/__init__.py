"""医保规则逆向自检系统 - CLI模块"""
from .commands import cli
from .stats_command import stats

# 注册 stats 命令
cli.add_command(stats)

__all__ = ["cli"]