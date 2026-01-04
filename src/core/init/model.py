'''
:brief 模型自动初始化与注册
'''
from __future__ import annotations
import importlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Protocol, TYPE_CHECKING

from config import CONFIG_PATH

logger = logging.getLogger("core.init.model")

# 配置文件路径
INIT_CONFIG_FILE = CONFIG_PATH / "init_models.json"


if TYPE_CHECKING:
    from core.EventBus import EventBus


class ModelInitializer(Protocol):
    '''
    :brief 模型初始化函数签名
    '''

    def __call__(
        self,
        *,
        first_start: bool,
        default_size: Optional[str],
        verify_by_loading: bool,
        event_bus: Optional["EventBus"] = None,
    ) -> None: ...


@dataclass
class ModelSpec:
    '''
    :brief 单个模型的初始化定义
    '''

    name: str
    initializer: ModelInitializer
    default_size: Optional[str] = None


class ModelRegistry:
    '''
    :brief 维护模型的初始化注册表
    '''

    def __init__(self):
        self._registry: Dict[str, ModelSpec] = {}

    def register(
        self,
        name: str,
        initializer: "ModelInitializer",
        default_size: Optional[str] = None,
    ) -> None:
        '''
        :brief 注册一个模型初始化函数
        '''
        if name in self._registry:
            logger.warning(
                f"Model '{name}' is already registered. Overwriting initializer."
            )

        self._registry[name] = ModelSpec(
            name=name, initializer=initializer, default_size=default_size
        )

    def values(self):
        return self._registry.values()

    def initialize_all(self, config: Dict[str, Any], event_bus: Optional["EventBus"] = None) -> None:
        '''
        :brief 根据配置逐个初始化模型
        '''
        first_start = bool(config.get("first_start", True))
        verify_by_loading = bool(config.get("verify_by_loading", True))
        models_cfg_raw = config.get("models", {})
        models_cfg: Dict[str, Any] = models_cfg_raw if isinstance(models_cfg_raw, dict) else {}

        for spec in self._registry.values():
            raw_entry = models_cfg.get(spec.name, {})
            default_size = spec.default_size

            if isinstance(raw_entry, str):
                default_size = raw_entry
            elif isinstance(raw_entry, dict):
                default_size = raw_entry.get("default_size", default_size)

            try:
                logger.info(
                    f"Initializing model '{spec.name}' "
                    f"(size={default_size or 'unspecified'}, first_start={first_start})"
                )
                spec.initializer(
                    first_start=first_start,
                    default_size=default_size,
                    verify_by_loading=verify_by_loading,
                    event_bus=event_bus,
                )
            except Exception:
                logger.exception(f"Failed to initialize model '{spec.name}'")


MODEL_REGISTRY = ModelRegistry()


def register_model(
    name: str,
    initializer: ModelInitializer,
    default_size: Optional[str] = None,
) -> None:
    '''
    :brief 提供给各模型用于注册初始化函数的入口
    '''
    MODEL_REGISTRY.register(name, initializer, default_size)


def _write_config(config: Dict[str, Any]) -> None:
    '''
    :brief 将初始化配置写回磁盘
    '''
    INIT_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    INIT_CONFIG_FILE.write_text(json.dumps(config, indent=4))


def load_init_config(registry: ModelRegistry) -> Dict[str, Any]:
    '''
    :brief 读取并补全初始化配置
    '''
    config: Dict[str, Any] = {
        "first_start": True,
        "verify_by_loading": True,
        "models": {},
    }
    changed = False

    models_cfg: Dict[str, Any] = config.setdefault("models", {})

    if INIT_CONFIG_FILE.exists():
        try:
            disk_config = json.loads(INIT_CONFIG_FILE.read_text())
            if isinstance(disk_config, dict):
                for key, value in disk_config.items():
                    if key == "models":
                        if isinstance(value, dict):
                            models_cfg.update(value)
                    else:
                        config[key] = value
        except json.JSONDecodeError:
            logger.warning("Init config is invalid JSON, recreating with defaults.")
            changed = True
    else:
        changed = True

    for spec in registry.values():
        if spec.name not in models_cfg or not isinstance(models_cfg[spec.name], (str, dict)):
            models_cfg[spec.name] = {}
            changed = True

        if isinstance(models_cfg[spec.name], dict):
            if "default_size" not in models_cfg[spec.name] and spec.default_size:
                models_cfg[spec.name]["default_size"] = spec.default_size
                changed = True

    if changed:
        _write_config(config)

    return config


def discover_and_register_models(model_root: Optional[Path] = None) -> None:
    '''
    :brief 自动发现并导入 model/model_xxx 包
    '''
    root = model_root or Path(__file__).resolve().parents[2] / "model"

    if not root.exists():
        logger.warning(f"Model directory not found: {root}")
        return

    for pkg in sorted(root.iterdir(), key=lambda p: p.name):
        if (
            pkg.is_dir()
            and pkg.name.startswith("model_")
            and (pkg / "__init__.py").exists()
        ):
            module_name = f"model.{pkg.name}"
            importlib.import_module(module_name)


def initialize_models(event_bus: Optional["EventBus"] = None) -> Dict[str, Any]:
    '''
    :brief 统一初始化所有已注册模型
    '''
    discover_and_register_models()
    config = load_init_config(MODEL_REGISTRY)
    MODEL_REGISTRY.initialize_all(config, event_bus=event_bus)

    if config.get("first_start", True):
        config["first_start"] = False
        _write_config(config)
        logger.info("First-start initialization finished. Flag set to false.")

    return config


def _init_entrypoint(
    *,
    event_bus: Optional["EventBus"] = None,
    state_store: Optional[object] = None,
    data_buffer: Optional[object] = None,
    **kwargs: Any,
) -> None:
    '''
    :brief core.init 入口注册包装
    '''
    logger.info("Models initialization begin.")
    config = initialize_models(event_bus=event_bus)
    logger.debug(f"Model init config: {config}")
    logger.info("Models initialization end.")


try:
    from core.init import register_initializer

    register_initializer(name="models", callback=_init_entrypoint, order=50)
except Exception:
    logger.debug("Failed to register model initializer into core.init", exc_info=True)


__all__ = [
    "initialize_models",
    "register_model",
    "discover_and_register_models",
    "MODEL_REGISTRY",
]

