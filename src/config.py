from pathlib import Path

ROOT_PATH = Path(__file__).parent

# 项目根目录（src 的上一级）
PROJECT_ROOT = ROOT_PATH.parent

# 配置文件目录（位于项目根目录下）
CONFIG_PATH = PROJECT_ROOT / "config"
CONFIG_PATH.mkdir(parents=True, exist_ok=True)

MODEL_PATH = ROOT_PATH / "model"
