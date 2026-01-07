'''主程序入口'''
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from core import MainController


if __name__ == "__main__":
    main = MainController()
    try:
        main.setup_hardware()
        main.start()
    except KeyboardInterrupt:
        main.logger.info("Received keyboard interrupt")
        main.stop(reason="user_request", detail="KeyboardInterrupt")
    except Exception as exc:
        main.logger.exception("Fatal error during main startup")
        main._publish_controller_error("main_startup", exc)
        main.stop(reason="exception", detail=str(exc))
