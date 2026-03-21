#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path

# 应用与 utils 位于 llm_review_disscusion/ 下；从本目录执行时必须加入路径，否则无法 import discussions 等
_APP_ROOT = Path(__file__).resolve().parent / 'llm_review_disscusion'
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))


def main():
    """Run administrative tasks."""
    # 对应 llm_review_disscusion/llm_review_disscusion/settings.py（内层配置包）
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'llm_review_disscusion.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
