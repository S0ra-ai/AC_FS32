'''
:brief Whisper模型下载和初始化脚本
:desc 下载Whisper模型并验证

:author xwj
:date 2026/01/06
:version 0.1.0
:history
    0.1.0 - 2026/01/06
        :brief 初始版本
'''
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from sub.logger import Logger
from core import discover_and_register_models, MODEL_REGISTRY
from core.EventBus import EventBus

logger = Logger.get_logger("DownloadWhisperModel")

def main():
    '''
    :brief 下载Whisper模型
    '''
    try:
        logger.info("=" * 60)
        logger.info("开始下载Whisper模型")
        logger.info("=" * 60)

        logger.info("发现并注册所有模型...")
        discover_and_register_models()

        event_bus = EventBus()

        logger.info("初始化Whisper模型...")
        config = {
            "first_start": True,
            "verify_by_loading": True,
            "models": {}
        }
        MODEL_REGISTRY.initialize_all(config, event_bus)
        logger.info("Whisper模型初始化完成")

        logger.info("=" * 60)
        logger.info("Whisper模型下载完成")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"下载Whisper模型失败: {e}")
        import traceback
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    main()
