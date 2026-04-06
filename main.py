"""医保规则逆向自检系统 - 主入口脚本

支持直接运行：python main.py check --data ...
或安装后使用：insurance-audit check --data ...
"""
import sys
from pathlib import Path

# 将项目根目录添加到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.cli.commands import cli

if __name__ == "__main__":
    cli()
