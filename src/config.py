from pathlib import Path

ROOT_PATH = Path(__file__).parent

CONFIG_PATH = ROOT_PATH / "config"
CONFIG_PATH.mkdir(parents=True, exist_ok=True)

MODEL_PATH = ROOT_PATH / "model"
