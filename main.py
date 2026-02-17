"""ForAI - 系统级 AI 输入助手
启动入口
"""

import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
project_root = str(Path(__file__).parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.app import ForAIApp
from src.utils.logger import log


def main() -> None:
    try:
        app = ForAIApp()
        exit_code = app.start()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        log.info("用户中断，退出")
    except Exception as e:
        log.exception("未处理异常: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
