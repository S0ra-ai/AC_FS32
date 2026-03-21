'''
:brief 模型自动初始化与注册
:desc 提供模型加载器抽象基类和自动发现注册机制

:author k1d
:date 2026/01/04
:version 1.1.0
:history
    1.1.0 - 2026/03/21
        :brief 新增模型预检 + 自动安装机制 (_verify_and_autoinstall_models)
    1.0.0 - 2026/01/04
        :brief 初始版本
'''
from __future__ import annotations
import importlib
import inspect
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Type, TYPE_CHECKING

from config import CONFIG_PATH, MODEL_PATH

logger = logging.getLogger("core.init.model")

# 配置文件路径
INIT_CONFIG_FILE = CONFIG_PATH / "models.json"


if TYPE_CHECKING:
    from core.EventBus import EventBus


class ModelLoader(ABC):
    '''
    :brief 模型加载器基类，所有模型加载器应继承此类
    
    :attr model_name: 模型名称，用于注册和配置识别
    :attr default_size: 默认模型尺寸，可选
    :attr model_dir: 模型文件存储目录
    '''
    
    model_name: str = ""
    default_size: Optional[str] = None
    
    def __init__(self):
        """
        初始化模型加载器，子类应设置 model_dir
        """
        self.model_dir: Optional[Path] = None
    
    @abstractmethod
    def initialize(
        self,
        *,
        first_start: bool,
        default_size: Optional[str],
        verify_by_loading: bool,
        event_bus: Optional["EventBus"] = None,
    ) -> None:
        """
        :brief 模型初始化接口，子类必须实现
        
        :param first_start: 是否首次启动
        :param default_size: 指定的模型尺寸
        :param verify_by_loading: 是否通过加载来验证模型
        :param event_bus: 事件总线，用于发布事件
        """
        pass
    
    @abstractmethod
    def verify(
        self, size: Optional[str] = None, load: bool = False
    ) -> tuple[str, bool]:
        """
        :brief 验证模型文件完整性
        
        :param size: 模型尺寸，None 表示验证所有
        :param load: 是否加载模型进行验证
        :return: (模型尺寸, 是否有效)
        """
        pass
    
    def get_allSizes(self) -> List[str]:
        """
        :brief 获取支持的所有模型尺寸
        
        :return: 模型尺寸列表
        """
        return []
    
    def install(self, size: Optional[str] = None) -> tuple[str, bool]:
        """
        :brief 下载/安装模型
        
        :param size: 模型尺寸，None 表示安装所有
        :return: (模型尺寸, 是否成功)
        """
        raise NotImplementedError("Subclass should implement install method")


class ModelInitializer(Protocol):
    '''
    :brief 模型初始化函数签名（保持向后兼容）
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
            except KeyboardInterrupt:
                logger.warning(f"Model '{spec.name}' initialization interrupted, skipping remaining models")
                break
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
            disk_config = json.loads(INIT_CONFIG_FILE.read_text(encoding='utf-8'))
            if isinstance(disk_config, dict):
                for key, value in disk_config.items():
                    if key == "models":
                        if isinstance(value, dict):
                            models_cfg.update(value)
                    else:
                        config[key] = value
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            logger.warning(f"Init config read/parse error: {e}, recreating with defaults.")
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
    :brief 自动发现并导入 model/model_xxx 包，注册所有 ModelLoader 子类
    '''
    root = model_root or MODEL_PATH

    if not root.exists():
        logger.warning(f"Model directory not found: {root}")
        return

    # 导入 ModelManager
    try:
        from core.ModelManager import get_model_manager
        model_manager = get_model_manager()
    except Exception as e:
        logger.warning(f"Failed to import ModelManager: {e}")
        model_manager = None

    # 导入所有符合条件的模型包
    imported_modules = []
    for pkg in sorted(root.iterdir(), key=lambda p: p.name):
        if (
            pkg.is_dir()
            and pkg.name.startswith("model_")
            and (pkg / "__init__.py").exists()
        ):
            module_name = f"model.{pkg.name}"
            try:
                module = importlib.import_module(module_name)
                imported_modules.append((pkg.name, module))
                logger.debug(f"Imported model module: {module_name}")
            except Exception as e:
                logger.error(f"Failed to import module {module_name}: {e}", exc_info=True)
    
    # 扫描所有继承 ModelLoader 的子类并自动注册
    for pkg_name, module in imported_modules:
        module_name = module.__name__
        for name, obj in inspect.getmembers(module, inspect.isclass):
            # 检查是否是 ModelLoader 的子类（但不是 ModelLoader 本身）
            if (
                issubclass(obj, ModelLoader) 
                and obj is not ModelLoader
                and obj.__module__ == module_name
            ):
                try:
                    # 实例化加载器
                    loader_instance = obj()
                    
                    # 获取模型名称，优先使用类属性，否则使用包名
                    model_name = getattr(obj, 'model_name', None) or pkg_name
                    default_size = getattr(obj, 'default_size', None)
                    
                    # 创建包装初始化函数
                    def make_initializer(loader):
                        def initializer(**kwargs):
                            loader.initialize(**kwargs)
                        return initializer
                    
                    # 自动注册到注册表
                    MODEL_REGISTRY.register(
                        name=model_name,
                        initializer=make_initializer(loader_instance),
                        default_size=default_size,
                    )
                    logger.info(f"Auto-registered ModelLoader: {name} as '{model_name}'")
                    
                    # 同时注册到 ModelManager
                    if model_manager is not None:
                        model_manager.register(model_name, loader_instance)
                        logger.debug(f"Registered to ModelManager: {model_name}")
                    
                except Exception as e:
                    logger.error(
                        f"Failed to register ModelLoader {name} from {module_name}: {e}",
                        exc_info=True
                    )


def _verify_and_autoinstall_models() -> None:
    '''
    :brief 验证已注册模型文件是否存在，缺失时自动安装
    :desc 遍历 MODEL_REGISTRY 中所有模型，通过 ModelManager 验证文件
          存在性。对缺失的模型尝试调用 install_models 脚本自动下载。
    '''
    try:
        from core.ModelManager import get_model_manager
        model_manager = get_model_manager()
    except Exception:
        logger.debug("ModelManager not available, skipping auto-install check")
        return

    if model_manager is None:
        return

    models = model_manager.get_model_list()
    if not models:
        return

    missing_models = []
    for name in models:
        try:
            ok = model_manager.verify_model(name)
            if not ok:
                missing_models.append(name)
        except Exception as e:
            logger.debug(f"Model '{name}' verification error: {e}")
            missing_models.append(name)

    if not missing_models:
        logger.info(f"All {len(models)} registered model(s) verified OK")
        return

    logger.warning(
        f"Missing models detected: {missing_models}. Attempting auto-install..."
    )

    # 尝试使用 install_models 脚本进行自动安装
    try:
        import sys
        from pathlib import Path
        scripts_dir = Path(__file__).resolve().parents[3] / "scripts"
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))

        from install_models import install_model
        for name in missing_models:
            # install_models 中使用的名称可能需要去掉 model_ 前缀
            short_name = name.replace("model_", "") if name.startswith("model_") else name
            try:
                logger.info(f"Auto-installing model '{short_name}'...")
                success = install_model(short_name, verify=False, prefer_original=False)
                if success:
                    logger.info(f"Model '{short_name}' auto-installed successfully")
                else:
                    logger.warning(f"Model '{short_name}' auto-install returned failure")
            except Exception as e:
                logger.warning(f"Model '{short_name}' auto-install failed: {e}")
    except ImportError:
        logger.warning("install_models script not available, skipping auto-install")
    except Exception as e:
        logger.warning(f"Auto-install process failed: {e}")


def initialize_models(event_bus: Optional["EventBus"] = None) -> Dict[str, Any]:
    '''
    :brief 统一初始化所有已注册模型
    :desc 发现并注册模型 → 验证并自动安装缺失模型 → 初始化所有模型
    '''
    discover_and_register_models()

    # 验证模型文件，缺失时自动安装
    _verify_and_autoinstall_models()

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
    try:
        logger.info("Models initialization begin.")
        config = initialize_models(event_bus=event_bus)
        logger.debug(f"Model init config: {config}")
        logger.info("Models initialization end.")
    except KeyboardInterrupt:
        logger.warning("Model initialization interrupted by user, continuing startup")
    except Exception:
        logger.exception("Model initialization failed, continuing startup")


try:
    from core.init import register_initializer

    register_initializer(name="models", callback=_init_entrypoint, order=50)
except Exception:
    logger.debug("Failed to register model initializer into core.init", exc_info=True)


__all__ = [
    "ModelLoader",
    "initialize_models",
    "register_model",
    "discover_and_register_models",
    "MODEL_REGISTRY",
]

