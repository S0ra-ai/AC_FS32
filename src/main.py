'''
:brief 主程序入口
:desc 实例化 MainController 并启动系统

:author k1d
:date 2025/12/27
:version 1.1.0
:history
    1.1.0 - 2026/03/15
        :brief 优化启动逻辑，确保工作目录为 src/
    1.0.0 - 2025/12/27
        :brief 初始版本
'''
import os
import sys
from pathlib import Path

# 确保工作目录和模块搜索路径为 src/
_SRC_DIR = Path(__file__).resolve().parent
os.chdir(_SRC_DIR)
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core import MainController


if __name__ == "__main__":
    main = MainController()
    try:
        main.setup_hardware()
        main.initialize_submodules()
        main.start()

        # 主循环
        main.logger.info("System running. Press Ctrl+C to stop.")
        main.run()
            
    except KeyboardInterrupt:
        main.logger.info("Keyboard interrupt received")
    except Exception as exc:
        main.logger.exception("Fatal startup error")
        main._publish_controller_error("main_startup", exc)
    finally:
        main.logger.info("Shutting down...")
        main.shutdown_submodules()
        main.stop(reason="shutdown", detail="Normal shutdown")
        main.logger.info("Stopped")


