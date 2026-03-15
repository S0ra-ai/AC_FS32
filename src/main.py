'''
:brief 主程序入口
:desc 实例化 MainController 并启动系统

:author k1d
:date 2025/12/27
:version 1.0.0
:history
    1.0.0 - 2025/12/27
        :brief 初始版本
'''
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from core import MainController


if __name__ == "__main__":
    main = MainController()
    try:
        main.logger.info("Initializing hardware...")
        main.setup_hardware()
        
        main.logger.info("Initializing submodules...")
        main.initialize_submodules()
        
        main.logger.info("System starting...")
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


