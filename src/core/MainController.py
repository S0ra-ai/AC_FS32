'''
:brief 主控模块

:author k1d
:date 2026/01/07
:version 0.4.4
:history
    0.4.4 - 2026/03/23
        :brief 移除 _play_audio_callback 中的重复重采样，由 AudioOutput 统一处理
    0.4.3 - 2026/03/23
        :brief _notify_startup 蜂鸣器/TTS 受 system.json 配置控制，蜂鸣器默认关闭
    0.4.2 - 2026/03/22
        :brief 测试平台跳过摄像头, 视频自动启动检查摄像头可用性
    0.4.1 - 2026/03/22
        :brief 持久 debug: 从 system.json debug.enabled 读取 (.env --init 写入)
    0.4.0 - 2026/03/22
        :brief __init__ 接受 debug 参数, debug 模式自动启用 Monitor
    0.3.5 - 2026/03/21
        :brief 子模块生命周期事件: SubmoduleStartedEvent/StoppedEvent 发布
    0.3.4 - 2026/03/21
        :brief 关闭 HAL 设备时调用 dispose() 释放 PyAudio 实例
    0.3.3 - 2026/03/21
        :brief 添加主循环心跳日志、线程存活监控、修复 _restart_system 竞态条件
    0.3.2 - 2026/03/20
        :brief 修复 MotorDriver 未 open()、音频 DeviceInfo 属性访问、日志级别从 system.json 读取
    0.3.1 - 2026/03/20
        :brief 系统启动后蜂鸣器短响 + TTS 播报"系统启动成功"
    0.3.0 - 2026/02/05
        :brief 添加 ConfigManager、HAL 设备访问、子模块热重载支持、MotorDriver 集成
    0.2.0 - 2026/01/09
        :brief 添加统一子模块管理机制
    0.1.0 - 2026/01/07
        :brief First Commit
'''

import logging
import os
import sys
import time
import threading
import traceback
import json
from queue import Queue, Empty
from pathlib import Path
from typing import Dict, Optional, Any, List

# 核心基础设施
from .EventBus import EventBus
from .StateStore import StateStore
from .DataBuffer import DataBuffer
from .StreamChannel import StreamChannel

# 内部模块 — 直接导入
from .ConfigManager import ConfigManager
from .ModelManager import get_model_manager
from .RestartCounter import RestartCounter
from .init import initialize_all
from .MonitorAPI import MonitorAPI
from .WorkflowEngine import WorkflowEngine
from .WatchdogService import WatchdogService
<<<<<<< HEAD
<<<<<<< HEAD
from .RemoteRescueService import RemoteRescueService
=======
from .ResourceGuard import ResourceGuard
>>>>>>> origin/feature/zhixun-res-07-resource-guard
=======
from .OfflineModeService import OfflineModeService
>>>>>>> origin/feature/zhixun-res-08-offline-mode

# HAL (硬件抽象层) — 直接导入基础设施
from .hal import (
    VideoDeviceManager,
    Camera,
    AudioDeviceManager,
    AudioInput,
    AudioOutput,
)

# HAL 硬件驱动 — 平台相关，允许缺失
import platform as _platform
_IS_LINUX = _platform.system() == "Linux"

try:
    from .hal import MotorDriver
except ImportError:
    MotorDriver = None  # type: ignore

try:
    from .hal import LidarDriver, LidarDeviceManager
except ImportError:
    LidarDriver = None  # type: ignore
    LidarDeviceManager = None  # type: ignore

# 公共状态键 - 子模块也可访问
from .pub.states import (
    KEY_SYSTEM_INITIALIZED,
    KEY_SYSTEM_RUNNING,
    KEY_SYSTEM_PLATFORM,
    KEY_SYSTEM_PHYSICAL_PLATFORM,
    KEY_SYSTEM_EFFECTIVE_PLATFORM,
    KEY_SYSTEM_MODE,
    KEY_SYSTEM_SIMULATION_MODE,
    KEY_SYSTEM_SIMULATION_PLATFORM,
    KEY_SYSTEM_VIDEO_ENABLED,
    KEY_SYSTEM_AUDIO_IN_ENABLED,
    KEY_SYSTEM_AUDIO_OUT_ENABLED,
    SYSTEM_MODE_NORMAL,
    SYSTEM_MODE_DEGRADED,
    SYSTEM_MODE_SAFE,
    PLATFORM_TEST,
    PLATFORM_CAR,
    PLATFORM_NAMES,
    PLATFORM_KEY_TO_CONST,
    KEY_MODEL_MANAGER_INITIALIZED,
    KEY_MODEL_MANAGER_AVAILABLE,
    KEY_MODEL_MANAGER_MODELS_COUNT,
    KEY_HAL_CAMERA_AVAILABLE,
    KEY_HAL_MICROPHONE_AVAILABLE,
    KEY_HAL_SPEAKER_AVAILABLE,
    KEY_HAL_MOTOR_DRIVER_AVAILABLE,
    KEY_HAL_MOTOR_DRIVER_PORT,
    KEY_HAL_LIDAR_AVAILABLE,
    KEY_HAL_LIDAR_DEVICE_PORT,
    KEY_HAL_LIDAR_TYPE,
    KEY_RESOURCE_LAST_WARNING,
    KEY_RESOURCE_LAST_ACTION,
    KEY_RESOURCE_LOG_HEAVY_PAUSED,
)

# 公共事件 - 子模块也可发布/订阅
from .pub.event import (
    VideoStreamControlEvent,
    AudioInputStreamControlEvent,
    AudioOutputStreamControlEvent,
    SubsystemErrorEvent,
    FatalSubsystemErrorEvent,
    ControllerErrorEvent,
    ExternalErrorEvent,
    SystemLifecycleEvent,
    SystemStartingEvent,
    SystemStartedEvent,
    SystemModeChangeEvent,
    SystemStoppingEvent,
    SystemStoppedEvent,
    SystemRestartingEvent,
    SystemRestartedEvent,
    SystemShutdownRequestEvent,
    # 子模块生命周期事件
    SubmoduleReloadRequestEvent,
    SubmoduleReloadingEvent,
    SubmoduleReloadedEvent,
    SubmoduleStartedEvent,
    SubmoduleStoppedEvent,
    SubmoduleErrorEvent,
)

# 私有状态键 - 仅主控使用
from .private.states import (
    KEY_MAIN_SHUTDOWN_REQUESTED,
    KEY_MAIN_RESTART_REQUESTED,
    KEY_MAIN_FATAL_ERROR_COUNT,
    KEY_MAIN_LAST_ERROR_TIME,
    KEY_INTERNAL_SUBMODULES_STATUS,
    KEY_INTERNAL_RESTART_ATTEMPTS,
    KEY_INTERNAL_UPTIME,
)

# 私有事件 - 仅主控使用
from .private.event import (
    MainControllerShutdownEvent,
    SubmoduleRestartRequestEvent,
)

from sub.logger import Logger


class MainController:
    '''
    :brief 主控类
    :desc
        负责系统初始化、资源调度、硬件生命周期管理及子模块统一管理
    '''
    
    # 子模块最大重启尝试次数（默认值，可被 system.json resilience.max_restart_attempts 覆盖）
    MAX_RESTART_ATTEMPTS = 3
    # 滑动窗口宽度（秒），可被 system.json resilience.restart_window_seconds 覆盖
    RESTART_WINDOW_SECONDS = 300.0
    # 模块稳定运行多久后清零计数（秒），可被 system.json resilience.stable_runtime_threshold_seconds 覆盖
    STABLE_RUNTIME_THRESHOLD_SECONDS = 60.0
    
    def __init__(self, debug: bool = False):
        self._start_time = time.time()
        # debug 优先级: --debug CLI (临时) > system.json debug.enabled (持久, 由 .env --init 写入)
        self._debug = debug or self._check_persistent_debug()
        
        # 1. 核心基础设施
        self._init_core_infrastructure()
        
        # 2. 日志系统
        self._init_logging()
        
        # 3. 平台与私有状态
        self._load_platform_config()
        self._load_resilience_config()
        self._init_watchdog_service()
        self._init_remote_rescue_service()
        self._init_private_states()
        self._subscribe_events()
        self._run_initializers()
        
        # 4. 数据流通道
        self._init_channels()
        
        # 5. 子模块与硬件变量
        self._init_submodule_vars()
        self._init_hal_vars()
<<<<<<< HEAD
        self._init_resource_guard()
        
=======
        self._init_offline_mode_service()

>>>>>>> origin/feature/zhixun-res-08-offline-mode
        # 6. 监控服务
        self._init_monitor_server()
        
        self._fatal_monitor.start()
    
    @staticmethod
    def _check_persistent_debug() -> bool:
        '''
        :brief 从 system.json 读取持久调试标志
        :desc .env 中的 AC_FS32_DEBUG 在 --init 时由 EnvBootstrap 写入 system.json
        :return True 表示启用持久调试模式
        '''
        try:
            from config import CONFIG_PATH
            config_file = CONFIG_PATH / "system.json"
            if config_file.exists():
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                debug_config = config.get("debug", {})
                return bool(debug_config.get("enabled", False))
        except Exception:
            pass
        return False
    
    def _init_core_infrastructure(self):
        '''
        :brief 初始化核心基础设施
        :desc EventBus、StateStore、DataBuffer、ConfigManager
        '''
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        
        self.config_manager: Optional[ConfigManager] = None
        from config import CONFIG_PATH, PROJECT_ROOT
        self.config_manager = ConfigManager.get_instance()
        self.config_manager.initialize(CONFIG_PATH)
        
        # 工作流引擎 (在 EventBus/StateStore 之后, 子模块之前)
        self.workflow_engine: Optional[WorkflowEngine] = None
        self.remote_rescue_service: Optional[RemoteRescueService] = None
        
        # .env 首次引导
        try:
            from .EnvBootstrap import run_env_bootstrap
            run_env_bootstrap(CONFIG_PATH, PROJECT_ROOT)
        except Exception as e:
            logging.getLogger(__name__).warning(f"[Bootstrap] 环境引导失败 (不影响启动): {e}")
        
        self._platform_type: int = PLATFORM_TEST
        self._system_mode: str = SYSTEM_MODE_NORMAL
        self._system_mode_lock = threading.RLock()
        self.offline_mode_service: Optional[OfflineModeService] = None
        self._safe_mode_enabled: bool = True
        self._degraded_after_fatal_count: int = 2
        self._safe_after_fatal_count: int = 4
        self._safe_stop_on_enter: bool = True
        self._degraded_disabled_modules = {
            "mapping",
            "map_builder",
            "slam",
            "voice_recognition",
            "wakeup_word",
            "text_to_speech",
            "perception_fusion",
            "person_follower",
        }
        self._degraded_disabled_keywords = (
            "mapping",
            "slam",
            "voice",
            "wakeup",
            "speech",
            "tts",
            "asr",
            "perception",
            "follower",
        )
        self._safe_allowed_modules = {
            "logger",
            "mqtt_client",
            "communication",
            "heartbeat",
        }
    
    def _init_logging(self):
        '''
        :brief 初始化日志系统
        :desc Logger 子模块初始化，输出系统环境信息。
              日志级别从 config/system.json 的 logging.default_level 读取，
              若未配置则默认 INFO。
        '''
        # 从 system.json 读取日志级别（EnvBootstrap 已在此之前运行）
        log_level = "INFO"
        if self.config_manager:
            try:
                system_cfg = self.config_manager.load("system")
                log_level = system_cfg.get("logging", {}).get("default_level", "INFO")
            except Exception:
                pass
        
        # type: ignore - Logger 接受 None 作为 StreamChannel 参数
        self.logger_mod = Logger(self.event_bus, self.state_store, self.data_buffer, None)  # type: ignore
        self.logger_mod.initialize(default_level=log_level)
        self.logger = Logger.get_logger("MainController")
        
        self.logger.info("System initializing...")
        self._log_system_info()
    
    def _init_channels(self):
        '''
        :brief 创建实时数据流通道
        :desc 用于模块间数据传输的 StreamChannel 字典。
              视频和音频通道注册 on_subscriber_change 回调，实现订阅者驱动的自动启停。
        '''
        self.channels: Dict[str, StreamChannel] = {
            "video_stream": StreamChannel("video_stream", maxsize=2,
                                          on_subscriber_change=self._on_stream_subscriber_change),
            "audio_input": StreamChannel("audio_input", maxsize=10,
                                         on_subscriber_change=self._on_stream_subscriber_change),
            "audio_output": StreamChannel("audio_output", maxsize=10),
            "lidar_stream": StreamChannel("lidar_stream", maxsize=5),
        }
    
    def _init_submodule_vars(self):
        '''
        :brief 初始化子模块管理变量
        '''
        self.submodules: Dict[str, Any] = {}
        self.submodule_configs: Dict[str, Dict] = {}
        self._submodule_lock = threading.RLock()
        # 滑动窗口重启计数器（替代旧的永不归零累加）
        self._restart_counter = RestartCounter(window_seconds=self.RESTART_WINDOW_SECONDS)
        # 稳定运行后清零的延迟定时器（按模块名）
        self._stable_reset_timers: Dict[str, threading.Timer] = {}
        self._stable_reset_lock = threading.Lock()
    
    def _init_hal_vars(self):
        '''
        :brief 初始化硬件设备变量与线程控制
        '''
        self.camera: Optional[Camera] = None
        self.mic: Optional[AudioInput] = None
        self.speaker: Optional[AudioOutput] = None
        self.motor_driver: Optional[Any] = None
        self.lidar: Optional[Any] = None
        self._lidar_thread: Optional[threading.Thread] = None
        
        # 线程控制（使用 threading.Event 保证跨线程可见性）
        self._running_event = threading.Event()
        self._restarting = threading.Event()  # 重启期间阻止主循环退出
        self.threads = []
        self._restart_lock = threading.Lock()
        self._fatal_queue: "Queue[FatalSubsystemErrorEvent]" = Queue(maxsize=100)
        self._fatal_monitor_running = True
        self._fatal_monitor = threading.Thread(
            target=self._fatal_monitor_loop,
            name="FatalErrorMonitor",
            daemon=True,
        )
        
        # 硬件状态标志（使用 threading.Event 保证跨线程可见性）
        self._video_enabled = threading.Event()
        self._audio_in_enabled = threading.Event()
        self._audio_out_enabled = threading.Event()
        self._speaker_open_failures = 0
        
        # 监控服务器
        self.monitor_server: Optional[Any] = None
        self.resource_guard: Optional[ResourceGuard] = None
    
    # --- 线程安全属性访问器 ---
    
    @property
    def running(self) -> bool:
        return self._running_event.is_set()
    
    @running.setter
    def running(self, value: bool):
        if value:
            self._running_event.set()
        else:
            self._running_event.clear()
    
    @property
    def video_enabled(self) -> bool:
        return self._video_enabled.is_set()
    
    @video_enabled.setter
    def video_enabled(self, value: bool):
        if value:
            self._video_enabled.set()
        else:
            self._video_enabled.clear()
    
    @property
    def audio_in_enabled(self) -> bool:
        return self._audio_in_enabled.is_set()
    
    @audio_in_enabled.setter
    def audio_in_enabled(self, value: bool):
        if value:
            self._audio_in_enabled.set()
        else:
            self._audio_in_enabled.clear()
    
    @property
    def audio_out_enabled(self) -> bool:
        return self._audio_out_enabled.is_set()
    
    @audio_out_enabled.setter
    def audio_out_enabled(self, value: bool):
        if value:
            self._audio_out_enabled.set()
        else:
            self._audio_out_enabled.clear()
    
    def _init_monitor_server(self):
        '''
        :brief 初始化监控服务
        :desc 使用 MonitorAPI (FastAPI) 提供监控服务。debug 模式下自动启用。
        '''
        from config import CONFIG_PATH
        
        config_file = CONFIG_PATH / "system.json"
        if not config_file.exists():
            if self._debug:
                self.logger.info("Debug mode: system.json not found, using default monitor config")
                monitor_config = {}
            else:
                self.logger.debug("System config not found, monitor server disabled")
                return
        else:
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                monitor_config = config.get("monitor", {})
            except Exception as e:
                self.logger.warning(f"Failed to read system config: {e}")
                if self._debug:
                    monitor_config = {}
                else:
                    return
        
        enabled = monitor_config.get("enabled", False)
        if self._debug and not enabled:
            self.logger.info("Debug mode: auto-enabling monitor server")
            enabled = True
        
        if not enabled:
            self.logger.info("Monitor server disabled by config")
            return
        
        try:
            host = monitor_config.get("host", "127.0.0.1")
            port = monitor_config.get("port", 9090)
            update_interval = monitor_config.get("update_interval", 0.5)
            
            self.monitor_server = MonitorAPI(
                event_bus=self.event_bus,
                state_store=self.state_store,
                data_buffer=self.data_buffer,
                channels=self.channels,
                host=host,
                port=port,
                update_interval=update_interval,
                main_controller=self,
                api_key=monitor_config.get("api_key"),
                cors_origins=monitor_config.get("cors_origins"),
                rate_limit=monitor_config.get("rate_limit", 10.0),
                ws_ping_interval=monitor_config.get("ws_ping_interval", 30.0),
                ws_max_message_size=monitor_config.get("ws_max_message_size", 65536),
            )
            self.logger.info(f"Monitor API initialized: http://{host}:{port}")
            
        except Exception as e:
            self.logger.warning(f"Failed to initialize monitor server: {e}")
    
    def _log_system_info(self):
        '''
        :brief 输出系统环境信息
        :desc 记录操作系统、Python版本、GPU信息等
        '''
        import platform
        import sys
        
        self.logger.info("=" * 60)
        self.logger.info("System Environment Information")
        self.logger.info("=" * 60)
        
        # 操作系统信息
        self.logger.info(f"OS: {platform.system()} {platform.release()} ({platform.version()})")
        self.logger.info(f"Platform: {platform.platform()}")
        self.logger.info(f"Architecture: {platform.machine()}")
        self.logger.info(f"Processor: {platform.processor()}")
        
        # Python信息
        self.logger.info(f"Python: {sys.version.split()[0]} ({platform.python_implementation()})")
        self.logger.info(f"Python Executable: {sys.executable}")
        
        # CUDA/GPU信息
        try:
            import torch
            self.logger.info(f"PyTorch: {torch.__version__}")
            
            if torch.cuda.is_available():
                self.logger.info(f"CUDA Available: Yes")
                self.logger.info(f"CUDA Version: {torch.version.cuda}")
                self.logger.info(f"GPU Count: {torch.cuda.device_count()}")
                
                for i in range(torch.cuda.device_count()):
                    gpu_name = torch.cuda.get_device_name(i)
                    gpu_memory = torch.cuda.get_device_properties(i).total_memory / 1024**3
                    self.logger.info(f"  GPU {i}: {gpu_name} ({gpu_memory:.2f} GB)")
                
                current_device = torch.cuda.current_device()
                self.logger.info(f"Current Device: cuda:{current_device}")
            else:
                self.logger.info(f"CUDA Available: No (using CPU)")
                self.logger.info(f"Inference Device: CPU")
        except ImportError:
            self.logger.warning("PyTorch not installed, GPU information unavailable")
        except Exception as e:
            self.logger.warning(f"Failed to get GPU info: {e}")
        
        # 内存信息
        try:
            import psutil
            mem = psutil.virtual_memory()
            self.logger.info(f"System Memory: {mem.total / 1024**3:.2f} GB (Available: {mem.available / 1024**3:.2f} GB)")
        except ImportError:
            pass
        except Exception as e:
            self.logger.debug(f"Failed to get memory info: {e}")
        
        self.logger.info("=" * 60)
    
    def _load_platform_config(self):
        '''
        :brief 加载平台类型配置
        :desc 优先从环境变量 AC_FS32_PLATFORM 读取平台类型，回退到 config/system.json 的 platform.type 字段
        '''
        from config import CONFIG_PATH
        
        # 优先: 环境变量 > 配置文件
        env_platform = os.environ.get("AC_FS32_PLATFORM", "").lower().strip()
        if env_platform:
            if env_platform == "dog":
                self.logger.warning("[Platform] dog 平台代码已迁入 bak，自动回退到 car")
                env_platform = "car"
            platform_map = {"test": PLATFORM_TEST, "car": PLATFORM_CAR}
            if env_platform in platform_map:
                self._platform_type = platform_map[env_platform]
                self.logger.info(f"[Platform] 从环境变量加载平台类型: {env_platform} ({self._platform_type})")
            else:
                self.logger.warning(f"[Platform] 未知平台类型环境变量: {env_platform}, 回退配置文件")
                env_platform = ""  # 标记回退
        
        if not env_platform:
            config_file = CONFIG_PATH / "system.json"
            if config_file.exists():
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    platform_cfg = config.get("platform", {})
                    self._platform_type = platform_cfg.get("type", PLATFORM_TEST)
                    if self._platform_type == 2:
                        self.logger.warning("[Platform] system.json 中的 dog 平台已归档，自动回退到 car")
                        self._platform_type = PLATFORM_CAR
                except Exception as e:
                    self.logger.warning(f"Failed to load platform config: {e}, defaulting to test platform")
                    self._platform_type = PLATFORM_TEST
        
        # 存入 StateStore
        self.state_store.set(KEY_SYSTEM_PLATFORM, self._platform_type)
        self.state_store.set(KEY_SYSTEM_PHYSICAL_PLATFORM, self._platform_type)
        self.state_store.set(KEY_SYSTEM_EFFECTIVE_PLATFORM, self._platform_type)
        self.state_store.set(KEY_SYSTEM_MODE, SYSTEM_MODE_NORMAL)
        self.state_store.set(KEY_SYSTEM_SIMULATION_MODE, False)
        self.state_store.set(KEY_SYSTEM_SIMULATION_PLATFORM, "")
        
        platform_name = PLATFORM_NAMES.get(self._platform_type, f"未知({self._platform_type})")
        self.logger.info(f"Platform: {platform_name} (type={self._platform_type})")
        
        # ARM Linux 上使用测试平台 → 醒目警告
        import platform as _platform
        if (self._platform_type == PLATFORM_TEST
                and _platform.machine() in ("aarch64", "armv7l")
                and sys.platform == "linux"):
            self.logger.warning("=" * 60)
            self.logger.warning("[Platform] 检测到 ARM Linux 但平台类型为 测试平台(0)")
            self.logger.warning("[Platform] 摄像头/电机/LiDAR 等硬件将被跳过!")
            self.logger.warning("[Platform] 请修改 config/system.json → platform.type")
            self.logger.warning("[Platform]   1 = 小车(Ackermann)")
            self.logger.warning("[Platform] 或设置环境变量: AC_FS32_PLATFORM=car")
            self.logger.warning("=" * 60)
    
    def _load_resilience_config(self):
        '''
        :brief 加载子模块韧性（重启窗口）配置
        :desc 从 config/system.json 的 resilience 段读取，覆盖类常量默认值
        '''
        from config import CONFIG_PATH
        config_file = CONFIG_PATH / "system.json"
        if not config_file.exists():
            return
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            res_cfg = config.get("resilience", {}) or {}
            window = res_cfg.get("restart_window_seconds")
            if isinstance(window, (int, float)) and window > 0:
                self.RESTART_WINDOW_SECONDS = float(window)
            max_attempts = res_cfg.get("max_restart_attempts")
            if isinstance(max_attempts, int) and max_attempts > 0:
                self.MAX_RESTART_ATTEMPTS = max_attempts
            stable = res_cfg.get("stable_runtime_threshold_seconds")
            if isinstance(stable, (int, float)) and stable > 0:
                self.STABLE_RUNTIME_THRESHOLD_SECONDS = float(stable)
            safe_cfg = res_cfg.get("safe_mode", {}) or {}
            self._safe_mode_enabled = bool(safe_cfg.get("enabled", self._safe_mode_enabled))
            degraded_after = safe_cfg.get("degraded_after_fatal_count")
            if isinstance(degraded_after, int) and degraded_after > 0:
                self._degraded_after_fatal_count = degraded_after
            safe_after = safe_cfg.get("safe_after_fatal_count")
            if isinstance(safe_after, int) and safe_after > 0:
                self._safe_after_fatal_count = safe_after
            if self._safe_after_fatal_count < self._degraded_after_fatal_count:
                self._safe_after_fatal_count = self._degraded_after_fatal_count
            self._safe_stop_on_enter = bool(safe_cfg.get("safe_stop_on_enter", self._safe_stop_on_enter))
            self._degraded_disabled_modules.update(
                str(name) for name in safe_cfg.get("degraded_disabled_modules", []) if name
            )
            self._safe_allowed_modules.update(
                str(name) for name in safe_cfg.get("safe_allowed_modules", []) if name
            )
            self.logger.info(
                f"[Resilience] window={self.RESTART_WINDOW_SECONDS}s "
                f"max_attempts={self.MAX_RESTART_ATTEMPTS} "
                f"stable_threshold={self.STABLE_RUNTIME_THRESHOLD_SECONDS}s "
                f"safe_mode_enabled={self._safe_mode_enabled} "
                f"degraded_after={self._degraded_after_fatal_count} "
                f"safe_after={self._safe_after_fatal_count}"
            )
        except Exception as e:
            self.logger.warning(f"Failed to load resilience config: {e}, using defaults")

    def _init_watchdog_service(self):
        '''
        :brief 初始化 RES-02 软件 liveness 看门狗
        :desc 从 config/system.json resilience.watchdog 读取配置并启动后台监控线程。
        '''
        watchdog_cfg: Dict[str, Any] = {}
        try:
            if self.config_manager:
                system_cfg = self.config_manager.load("system")
                watchdog_cfg = (system_cfg.get("resilience", {}) or {}).get("watchdog", {}) or {}
        except Exception as e:
            self.logger.warning(f"[Watchdog] Failed to load watchdog config: {e}, using defaults")
        self.watchdog_service = WatchdogService.from_config(self.event_bus, watchdog_cfg)
        self.watchdog_service.start()

<<<<<<< HEAD
<<<<<<< HEAD
    def _init_remote_rescue_service(self):
        '''
        :brief 初始化 RES-06 远程救援服务
        :desc 从 config/system.json resilience.remote_rescue 读取配置；未配置密钥时服务会拒绝执行命令。
        '''
        try:
            system_cfg: Dict[str, Any] = {}
            if self.config_manager:
                system_cfg = self.config_manager.load("system")
            self.remote_rescue_service = RemoteRescueService.from_system_config(
                self.event_bus,
                self.state_store,
                system_cfg,
                main_controller=self,
            )
            self.remote_rescue_service.start()
        except Exception as e:
            self.logger.warning(f"[RemoteRescue] Failed to initialize service: {e}")
            self.remote_rescue_service = None
=======
    def _init_resource_guard(self):
        '''
        :brief 初始化 RES-07 资源监控守护
        :desc 从 config/system.json resilience.resource_guard 读取配置，默认关闭以避免开发机误触发 SAFE。
        '''
        system_cfg: Dict[str, Any] = {}
        try:
            if self.config_manager:
                system_cfg = self.config_manager.load("system")
        except Exception as e:
            self.logger.warning(f"[ResourceGuard] Failed to load config: {e}, using defaults")

        def _battery_reader():
            motor = getattr(self, "motor_driver", None)
            if motor is None or not hasattr(motor, "get_battery"):
                return None
            return motor.get_battery()

        def _return_home_available():
            return any(
                hasattr(module, "return_home") or hasattr(module, "request_return_home")
                for module in getattr(self, "submodules", {}).values()
            )

        self.resource_guard = ResourceGuard.from_system_config(
            self.event_bus,
            self.state_store,
            system_cfg,
            mode_change_callback=self._transition_system_mode,
            battery_reader=_battery_reader,
            return_home_available_reader=_return_home_available,
        )
        self.state_store.set(KEY_RESOURCE_LAST_WARNING, "")
        self.state_store.set(KEY_RESOURCE_LAST_ACTION, "")
        self.state_store.set(KEY_RESOURCE_LOG_HEAVY_PAUSED, False)
>>>>>>> origin/feature/zhixun-res-07-resource-guard
=======
    def _init_offline_mode_service(self):
        '''
        :brief 初始化 RES-08 离线模式服务
        :desc 读取 resilience.offline_mode 配置；服务启动在 start() 中执行，避免初始化期误判离线。
        '''
        offline_cfg: Dict[str, Any] = {}
        try:
            if self.config_manager:
                system_cfg = self.config_manager.load("system")
                offline_cfg = (system_cfg.get("resilience", {}) or {}).get("offline_mode", {}) or {}
        except Exception as e:
            self.logger.warning(f"[OfflineMode] Failed to load offline config: {e}, using defaults")
        try:
            from config import PROJECT_ROOT
            self.offline_mode_service = OfflineModeService.from_config(
                self.event_bus,
                self.state_store,
                offline_cfg,
                mode_transition_hook=self._transition_system_mode,
                flush_hook=self._flush_offline_buffer_to_backend,
                has_active_fatal_hook=self._has_active_fatal_condition,
                project_root=PROJECT_ROOT,
            )
        except Exception as e:
            self.offline_mode_service = None
            self.logger.warning(f"[OfflineMode] Failed to initialize service: {e}")

    def _flush_offline_buffer_to_backend(self, summary: Dict[str, Any]) -> bool:
        '''
        :brief 通过 MQTT hook 将离线摘要放入后端发送队列；无连接时显式保留本地缓存
        '''
        if not self.state_store.get("mqtt_client.connected", False):
            self.logger.warning("[OfflineMode] MQTT unavailable; offline buffer remains cached locally")
            return False
        try:
            from sub.mqtt_client.events import TelemetryPublishEvent
            self.event_bus.publish(TelemetryPublishEvent(
                source="OfflineModeService",
                topic_suffix="events/offline-buffer",
                payload=summary,
                qos=1,
            ))
            self.logger.info(
                "[OfflineMode] Queued %s offline record(s) for backend replay",
                summary.get("record_count", 0),
            )
            return True
        except Exception as exc:
            self.logger.warning(f"[OfflineMode] Failed to queue offline buffer replay: {exc}")
            return False

    def _has_active_fatal_condition(self) -> bool:
        '''
        :brief 判断是否仍存在阻止恢复 NORMAL 的活动致命状态
        '''
        if self.get_system_mode() == SYSTEM_MODE_SAFE:
            return True
        statuses = self.state_store.get(KEY_INTERNAL_SUBMODULES_STATUS, {}) or {}
        return any(status in ("failed", "error") for status in statuses.values())
>>>>>>> origin/feature/zhixun-res-08-offline-mode

    def get_platform(self) -> int:
        '''
        :brief 获取当前平台类型
        :return: 平台类型常量 (PLATFORM_TEST=0, PLATFORM_CAR=1)
        '''
        return self._platform_type

    def get_physical_platform(self) -> int:
        '''
        :brief 获取物理平台类型
        :return: 平台类型常量
        '''
        return self._platform_type

    def get_effective_platform(self) -> int:
        '''
        :brief 获取当前生效平台类型
        :desc 仿真模式下返回选中的仿真平台，否则返回物理平台。
        '''
        if self.state_store.get(KEY_SYSTEM_SIMULATION_MODE, False):
            sim_platform = str(self.state_store.get(KEY_SYSTEM_SIMULATION_PLATFORM, "")).strip().lower()
            return PLATFORM_KEY_TO_CONST.get(sim_platform, self._platform_type)
        return int(self.state_store.get(KEY_SYSTEM_EFFECTIVE_PLATFORM, self._platform_type))

    def get_system_mode(self) -> str:
        '''
        :brief 获取当前系统运行模式
        :return NORMAL / DEGRADED / SAFE
        '''
        return str(self.state_store.get(KEY_SYSTEM_MODE, self._system_mode))

    def _transition_system_mode(self, new_mode: str, reason: str, source: str = "MainController") -> bool:
        '''
        :brief 切换系统运行模式并发布公共事件
        :return True 表示发生了实际切换
        '''
        if new_mode not in (SYSTEM_MODE_NORMAL, SYSTEM_MODE_DEGRADED, SYSTEM_MODE_SAFE):
            self.logger.warning(f"[SafeMode] Ignore unknown system mode: {new_mode}")
            return False

        with self._system_mode_lock:
            old_mode = self.get_system_mode()
            if old_mode == new_mode:
                return False
            self._system_mode = new_mode
            self.state_store.set(KEY_SYSTEM_MODE, new_mode)

        self.logger.warning(f"[SafeMode] System mode changed: {old_mode} -> {new_mode}, reason={reason}")
        self.event_bus.publish(SystemModeChangeEvent(
            source=source,
            old_mode=old_mode,
            new_mode=new_mode,
            reason=reason,
        ))
        self._apply_mode_runtime_restrictions(new_mode, reason)
        return True

    def _evaluate_safe_mode_policy(self, fatal_count: int, event: Optional[FatalSubsystemErrorEvent] = None) -> None:
        '''
        :brief 根据 fatal 计数和 watchdog stale 事件执行 RES-03 三级降级策略
        '''
        if not self._safe_mode_enabled:
            return

        is_watchdog_stale = getattr(event, "error_code", "") == "RES_WD_TIMEOUT"
        reason = (
            f"watchdog_stale:{getattr(event, 'module', '')}"
            if is_watchdog_stale else f"fatal_count:{fatal_count}"
        )
        if fatal_count >= self._safe_after_fatal_count:
            self._transition_system_mode(SYSTEM_MODE_SAFE, reason, source=getattr(event, "source", "MainController"))
        elif fatal_count >= self._degraded_after_fatal_count:
            self._transition_system_mode(SYSTEM_MODE_DEGRADED, reason, source=getattr(event, "source", "MainController"))

    def _apply_mode_runtime_restrictions(self, mode: str, reason: str) -> None:
        '''
        :brief 模式切换后的即时运行时收敛：停止高风险模块和运动链路
        '''
        if mode not in (SYSTEM_MODE_DEGRADED, SYSTEM_MODE_SAFE):
            return

        if mode == SYSTEM_MODE_SAFE and self._safe_stop_on_enter:
            self._enter_safe_stop(reason)

        if mode == SYSTEM_MODE_SAFE:
            self.video_enabled = False
            self.audio_in_enabled = False
            self.audio_out_enabled = False
            self.state_store.set(KEY_SYSTEM_VIDEO_ENABLED, False)
            self.state_store.set(KEY_SYSTEM_AUDIO_IN_ENABLED, False)
            self.state_store.set(KEY_SYSTEM_AUDIO_OUT_ENABLED, False)

        self._shutdown_disallowed_submodules(mode)

    def _is_module_allowed_in_mode(self, module_name: str, mode: Optional[str] = None) -> bool:
        '''
        :brief 判断子模块是否允许在当前运行模式加载/运行
        '''
        current_mode = mode or self.get_system_mode()
        name = module_name.lower()
        if current_mode == SYSTEM_MODE_NORMAL:
            return True
        if current_mode == SYSTEM_MODE_SAFE:
            return name in self._safe_allowed_modules
        if current_mode == SYSTEM_MODE_DEGRADED:
            if name in self._degraded_disabled_modules:
                return False
            return not any(keyword in name for keyword in self._degraded_disabled_keywords)
        return True

    def _shutdown_disallowed_submodules(self, mode: str) -> None:
        '''
        :brief 关闭当前模式下不允许继续运行的子模块
        '''
        with self._submodule_lock:
            module_names = [
                name for name in list(self.submodules.keys())
                if not self._is_module_allowed_in_mode(name, mode)
            ]

        for module_name in module_names:
            try:
                instance = self.submodules.get(module_name)
                if instance and hasattr(instance, "shutdown"):
                    instance.shutdown()
                self._unregister_watchdog_submodule(module_name)
                with self._submodule_lock:
                    self.submodules.pop(module_name, None)
                    self.submodule_configs.pop(module_name, None)
                self._update_submodule_status(module_name, f"stopped_by_{mode.lower()}")
                self.event_bus.publish(SubmoduleStoppedEvent(
                    source="MainController",
                    module_name=module_name,
                    reason=f"system_mode_{mode.lower()}",
                    detail="RES-03 mode restriction",
                ))
                self.logger.warning(f"[SafeMode] Module '{module_name}' stopped in {mode} mode")
            except Exception as exc:
                self.logger.warning(f"[SafeMode] Failed to stop module '{module_name}' in {mode}: {exc}")

    def _enter_safe_stop(self, reason: str) -> None:
        '''
        :brief SAFE 入口执行安全停机路径：优先模块 estop，其次 HAL 电机零速/看门狗
        '''
        try:
            from sub.controller.events import ChassisEmergencyStopEvent, ChassisStopEvent
            self.event_bus.publish(ChassisEmergencyStopEvent(source="MainController", reason=reason))
            self.event_bus.publish(ChassisStopEvent(source="MainController", emergency=True))
        except Exception as exc:
            self.logger.debug(f"[SafeMode] Chassis emergency event skipped: {exc}")

        controller = self.submodules.get("controller") if hasattr(self, "submodules") else None
        for method_name in ("emergency_stop", "stop"):
            method = getattr(controller, method_name, None) if controller else None
            if callable(method):
                try:
                    method()
                except Exception as exc:
                    self.logger.warning(f"[SafeMode] controller.{method_name} failed: {exc}")

        motor = getattr(self, "motor_driver", None)
        if not motor:
            return

        for method_name in ("emergency_stop", "safe_stop"):
            method = getattr(motor, method_name, None)
            if callable(method):
                try:
                    method()
                    return
                except Exception as exc:
                    self.logger.warning(f"[SafeMode] motor.{method_name} failed: {exc}")

        try:
            if hasattr(motor, "set_motor_speed"):
                motor.set_motor_speed([[1, 0.0], [2, 0.0], [3, 0.0], [4, 0.0]])
            if hasattr(motor, "set_motor_duty"):
                motor.set_motor_duty([[1, 0], [2, 0], [3, 0], [4, 0]])
            if hasattr(motor, "stop_watchdog"):
                motor.stop_watchdog()
        except Exception as exc:
            self.logger.warning(f"[SafeMode] HAL safe stop failed: {exc}")

    def _load_submodule_config(self) -> Dict[str, Any]:
        '''
        :brief 加载子模块配置
        :desc 从 config/submodules.json 读取子模块配置
        :return: 配置字典
        '''
        from config import CONFIG_PATH
        
        config_file = CONFIG_PATH / "submodules.json"
        default_config = {
            "enabled_modules": [],
            "modules": {}
        }
        
        if config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    default_config.update(config)
                    self.logger.info(f"Loaded submodule config from {config_file}")
            except Exception as e:
                self.logger.warning(f"Failed to load submodule config: {e}, using defaults")
        else:
            self.logger.warning(f"Submodule config file not found: {config_file}")

        try:
            default_config = self._apply_runtime_profile(default_config)
        except Exception as e:
            self.logger.warning(f"Failed to apply runtime profile: {e}")
        
        return default_config

    def _apply_runtime_profile(self, submodule_config: dict) -> dict:
        '''
        :brief 按 AC_FS32_PROFILE 或 system.json runtime.profile 应用运行 Profile
        '''
        from config import CONFIG_PATH
        from core.runtime_profiles import apply_runtime_profile, select_runtime_profile

        profile_file = CONFIG_PATH / "runtime_profiles.json"
        if not profile_file.exists():
            return submodule_config
        with open(profile_file, 'r', encoding='utf-8') as f:
            profiles_config = json.load(f)
        requested = os.environ.get("AC_FS32_PROFILE", "")
        system_file = CONFIG_PATH / "system.json"
        if not requested and system_file.exists():
            with open(system_file, 'r', encoding='utf-8') as f:
                system_config = json.load(f)
                requested = str(system_config.get("runtime", {}).get("profile", ""))
        profile = select_runtime_profile(profiles_config, requested)
        if not profile:
            return submodule_config
        merged = apply_runtime_profile(submodule_config, profile)
        self.state_store.set("system.runtime.profile", merged.get("active_profile", ""))
        self.logger.info(f"Applied runtime profile: {merged.get('active_profile', '')}")
        return merged
    
    def initialize_submodules(self):
        '''
        :brief 初始化所有已启用的子模块
        :desc 根据配置文件加载并初始化子模块，支持自动启动
        '''
        self.logger.info("Initializing submodules...")
        
        config = self._load_submodule_config()
        enabled_modules = config.get("enabled_modules", [])
        modules_config = config.get("modules", {})
        
        for module_name in enabled_modules:
            if module_name == "logger":
                # Logger 已在 __init__ 中初始化
                continue
            if not self._is_module_allowed_in_mode(module_name):
                self.logger.warning(
                    f"[SafeMode] Module '{module_name}' skipped in {self.get_system_mode()} mode"
                )
                self._update_submodule_status(module_name, f"disabled_by_{self.get_system_mode().lower()}")
                continue

            module_cfg = modules_config.get(module_name, {})
            if not module_cfg.get("enabled", True):
                self.logger.info(f"Module '{module_name}' is disabled, skipping")
                continue
            
            try:
                self._load_and_init_submodule(module_name, module_cfg)
            except Exception as e:
                self.logger.error(f"Failed to initialize module '{module_name}': {e}")
                self._publish_controller_error(f"initialize_submodule_{module_name}", e)
        
        self.logger.info(f"Initialized {len(self.submodules)} submodule(s)")
        
        # 初始化工作流引擎 (需要在子模块加载之后, 以便注入子模块注册表)
        self._init_workflow_engine()
    
    def _init_workflow_engine(self):
        '''
        :brief 初始化工作流引擎
        :desc 加载工作流定义, 注入 EventBus/StateStore/子模块注册表
        '''
        try:
            from config import CONFIG_PATH
            self.workflow_engine = WorkflowEngine(
                event_bus=self.event_bus,
                state_store=self.state_store,
                submodule_registry=self.submodules,
            )
            self.workflow_engine.initialize()
            
            workflows_file = CONFIG_PATH / "workflows.json"
            count = self.workflow_engine.load_from_file(str(workflows_file))
            self.logger.info(f"WorkflowEngine ready: {count} workflow(s) loaded")
        except Exception as e:
            self.logger.warning(f"WorkflowEngine init failed (non-fatal): {e}")
            self.workflow_engine = None
    
    def _resolve_submodule_class(self, module, module_name: str, module_cfg: Dict[str, Any]):
        '''
        :brief 解析子模块主类
        :desc 优先使用配置中指定的 class_name，否则按命名规范自动检测
        :param module: 已导入的模块对象
        :param module_name: 模块名称
        :param module_cfg: 模块配置
        :return: 模块主类
        :raises AttributeError: 找不到主类时抛出
        '''
        # 优先使用配置中指定的类名
        explicit_class_name = module_cfg.get("class_name")
        
        if explicit_class_name:
            module_class = getattr(module, explicit_class_name, None)
            if module_class:
                self.logger.debug(f"Found explicit class '{explicit_class_name}' for module '{module_name}'")
                return module_class
            else:
                self.logger.warning(f"Configured class '{explicit_class_name}' not found for module '{module_name}', trying auto-detect")
        
        # 自动检测：尝试多种命名规范
        class_name = ''.join(word.capitalize() for word in module_name.split('_'))
        
        possible_names = [
            class_name,                          # WakeupWord
            f"{class_name}Controller",           # WakeupWordController
            f"{class_name}Module",               # WakeupWordModule
            module_name.replace('_', '').title() # wakeupword
        ]
        
        for name in possible_names:
            module_class = getattr(module, name, None)
            if module_class:
                self.logger.debug(f"Auto-detected class '{name}' for module '{module_name}'")
                return module_class
        
        raise AttributeError(f"Cannot find main class for module '{module_name}'")
    
    def _load_and_init_submodule(self, module_name: str, module_cfg: Dict[str, Any]):
        '''
        :brief 加载并初始化单个子模块
        :desc 动态导入子模块类，实例化并调用 initialize()
        
        :param module_name: 模块名称（如 "voice_recognition"）
        :param module_cfg: 模块配置字典
        '''
        self.logger.info(f"Loading module: {module_name}")
        
        # 动态导入模块
        try:
            module = __import__(f"sub.{module_name}", fromlist=[''])
            
            # 解析子模块主类
            module_class = self._resolve_submodule_class(module, module_name, module_cfg)
            
            # 实例化模块
            instance = module_class(
                self.event_bus,
                self.state_store,
                self.data_buffer,
                self.channels.get("audio_input")  # 默认使用 audio_input 通道
            )
            
            # 注入主控引用（用于访问 HAL 设备和 ConfigManager）
            if hasattr(instance, 'set_main_controller'):
                instance.set_main_controller(self)
            
            # 加载模块配置
            init_config = self._load_module_init_config(module_name, module_cfg)
            
            # 调用 initialize()
            instance.initialize(**init_config)
            
            # 保存实例
            self.submodules[module_name] = instance
            self.submodule_configs[module_name] = module_cfg
            self._register_watchdog_submodule(module_name, instance, module_cfg)
            
            # 更新状态
            self._update_submodule_status(module_name, "initialized")
            
            self.logger.info(f"Module '{module_name}' initialized successfully")
            
            # 发布子模块启动事件
            self.event_bus.publish(SubmoduleStartedEvent(
                source="MainController",
                module_name=module_name,
            ))
            
            # 自动启动（如果配置）
            auto_start = module_cfg.get("auto_start", False)
            if auto_start and hasattr(instance, 'start'):
                try:
                    instance.start()
                    self.logger.info(f"Module '{module_name}' auto-started")
                    self._update_submodule_status(module_name, "running")
                except Exception as e:
                    self.logger.warning(f"Failed to auto-start module '{module_name}': {e}")
            
        except ImportError as e:
            self.logger.error(f"Failed to import module '{module_name}': {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to load module '{module_name}': {e}")
            self._unregister_watchdog_submodule(module_name)
            raise

    def _register_watchdog_submodule(self, module_name: str, instance: Any, module_cfg: Dict[str, Any]) -> None:
        '''
        :brief 将子模块注册到 RES-02 软件看门狗
        :param module_name: 子模块名称
        :param instance: 子模块实例
        :param module_cfg: submodules.json 中该模块配置
        '''
        watchdog = getattr(self, "watchdog_service", None)
        if watchdog is None:
            return
        try:
            wd_cfg = (module_cfg.get("watchdog", {}) or {})
            timeout = wd_cfg.get("timeout_seconds")
            interval = wd_cfg.get("heartbeat_interval_seconds")
            watchdog.register(
                module_name,
                timeout_seconds=timeout,
                heartbeat_interval_seconds=interval,
            )
            if hasattr(instance, "tick_heartbeat"):
                instance.tick_heartbeat()
        except Exception as e:
            self.logger.warning(f"[Watchdog] Failed to register submodule '{module_name}': {e}")

    def _unregister_watchdog_submodule(self, module_name: str) -> None:
        '''
        :brief 从 RES-02 软件看门狗注销子模块
        '''
        watchdog = getattr(self, "watchdog_service", None)
        if watchdog is None:
            return
        try:
            watchdog.unregister(module_name)
        except Exception as e:
            self.logger.warning(f"[Watchdog] Failed to unregister submodule '{module_name}': {e}")
    
    def _load_module_init_config(self, module_name: str, module_cfg: Dict[str, Any]) -> Dict[str, Any]:
        '''
        :brief 加载模块初始化配置
        :desc 从模块配置文件或配置字典中读取初始化参数
        
        :param module_name: 模块名称
        :param module_cfg: 模块配置字典
        :return: 初始化参数字典
        '''
        from config import CONFIG_PATH
        
        # 如果指定了配置文件，从文件加载
        config_file_name = module_cfg.get("config_file")
        if config_file_name:
            config_file = CONFIG_PATH / config_file_name
            if config_file.exists():
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        return json.load(f)
                except Exception as e:
                    self.logger.warning(f"Failed to load config file '{config_file}': {e}")
        
        # 否则使用配置字典中的 config 部分
        return module_cfg.get("config", {})
    
    def shutdown_submodules(self):
        '''
        :brief 关闭所有子模块
        :desc 按初始化的逆序关闭所有子模块
        '''
        # 先关闭工作流引擎 (可能有正在运行的工作流)
        if self.workflow_engine:
            try:
                self.workflow_engine.shutdown()
            except Exception as e:
                self.logger.error(f"Error shutting down WorkflowEngine: {e}")
        
        self.logger.info("Shutting down submodules...")
        
        # 逆序关闭
        for module_name in reversed(list(self.submodules.keys())):
            try:
                instance = self.submodules[module_name]
                if hasattr(instance, 'shutdown'):
                    instance.shutdown()
                    self.logger.info(f"Module '{module_name}' shut down")
                    self._update_submodule_status(module_name, "stopped")
                    
                    # 发布子模块停止事件
                    self.event_bus.publish(SubmoduleStoppedEvent(
                        source="MainController",
                        module_name=module_name,
                    ))
            except Exception as e:
                self.logger.error(f"Error shutting down module '{module_name}': {e}")
            finally:
                self._unregister_watchdog_submodule(module_name)
        
        self.submodules.clear()
        self.logger.info("All submodules shut down")
    
    # ============ 公共接口方法 ============
    
    def get_config_manager(self) -> Optional[ConfigManager]:
        '''
        :brief 获取配置管理器
        :return: ConfigManager 实例或 None
        '''
        return self.config_manager
    
    def get_hal_device(self, device_type: str) -> Optional[Any]:
        '''
        :brief 获取 HAL 硬件设备
        :param device_type: 设备类型 ("camera", "microphone", "speaker", "motor")
        :return: HAL 设备实例或 None
        
        :example
            ```python
            # 在子模块中
            mic = self.get_hal_device("microphone")
            if mic:
                mic.subscribe(self._on_audio_data)
                mic.start_capture()
            ```
        '''
        device_map = {
            "camera": self.camera,
            "video": self.camera,
            "microphone": self.mic,
            "mic": self.mic,
            "audio_input": self.mic,
            "speaker": self.speaker,
            "audio_output": self.speaker,
            "motor": self.motor_driver,
            "motor_driver": self.motor_driver,
            "lidar": self.lidar,
        }
        return device_map.get(device_type.lower())
    
    def get_channel(self, channel_name: str) -> Optional[StreamChannel]:
        '''
        :brief 获取数据流通道
        :param channel_name: 通道名称 ("video_stream", "audio_input", "audio_output")
        :return: StreamChannel 实例或 None
        '''
        return self.channels.get(channel_name)
    
    def reload_submodule(self, module_name: str, **kwargs) -> bool:
        '''
        :brief 热重载子模块
        :desc 
            1. 发布重载开始事件
            2. 关闭现有模块实例
            3. 清理 sys.modules 中的模块缓存
            4. 重新加载并初始化模块
            5. 发布重载完成事件
        
        :param module_name: 模块名称
        :param kwargs: 新的配置参数（可选）
        :return: 重载是否成功
        '''
        if module_name not in self.submodules:
            self.logger.warning(f"Cannot reload unknown submodule: {module_name}")
            return False
        
        with self._submodule_lock:
            self.logger.info(f"Reloading module: {module_name}")
            
            # 发布重载开始事件
            self.event_bus.publish(SubmoduleReloadingEvent(
                source="MainController",
                module_name=module_name,
                reason="manual_reload"
            ))
            
            success = False
            error_msg = ""
            
            try:
                # 1. 获取现有实例和配置
                old_instance = self.submodules.get(module_name)
                module_cfg = self.submodule_configs.get(module_name, {})
                
                # 2. 关闭现有实例
                if old_instance and hasattr(old_instance, 'shutdown'):
                    self._unregister_watchdog_submodule(module_name)
                    old_instance.shutdown()
                    self.logger.debug(f"Old instance of '{module_name}' shut down")
                
                # 3. 清理 sys.modules 缓存
                self._cleanup_module_cache(module_name)
                
                # 4. 合并新配置
                if kwargs:
                    module_cfg = module_cfg.copy()
                    module_cfg.setdefault("config", {}).update(kwargs)
                
                # 5. 重新加载模块
                self._load_and_init_submodule(module_name, module_cfg)
                
                success = True
                self.logger.info(f"Module '{module_name}' reloaded successfully")
                
            except Exception as e:
                error_msg = str(e)
                self.logger.error(f"Failed to reload module '{module_name}': {e}")
                traceback.print_exc()
                self._update_submodule_status(module_name, "error")
            
            # 发布重载完成事件
            self.event_bus.publish(SubmoduleReloadedEvent(
                source="MainController",
                module_name=module_name,
                success=success,
                error_message=error_msg
            ))
            
            return success
    
    def _cleanup_module_cache(self, module_name: str):
        '''
        :brief 清理模块缓存
        :desc 从 sys.modules 中移除模块及其子模块
        :param module_name: 模块名称
        '''
        prefix = f"sub.{module_name}"
        modules_to_remove = [
            key for key in sys.modules.keys()
            if key == prefix or key.startswith(f"{prefix}.")
        ]
        
        for mod_key in modules_to_remove:
            del sys.modules[mod_key]
            self.logger.debug(f"Removed module from cache: {mod_key}")

    def _init_private_states(self):
        '''
        :brief 初始化主控私有状态
        '''
        self.logger.debug("Initializing private states...")
        self.state_store.set(KEY_MAIN_SHUTDOWN_REQUESTED, False)
        self.state_store.set(KEY_MAIN_RESTART_REQUESTED, False)
        self.state_store.set(KEY_MAIN_FATAL_ERROR_COUNT, 0)
        self.state_store.set(KEY_MAIN_LAST_ERROR_TIME, 0.0)
        self.state_store.set(KEY_INTERNAL_SUBMODULES_STATUS, {})
        self.state_store.set(KEY_INTERNAL_RESTART_ATTEMPTS, {})
        self.state_store.set(KEY_INTERNAL_UPTIME, 0.0)
        self.logger.debug("Private states initialized successfully")

    def _subscribe_events(self):
        '''
        :brief 订阅所有事件
        '''
        self.logger.debug("Subscribing to events...")
        # 公共事件 - 错误处理
        self.event_bus.subscribe(SubsystemErrorEvent, self._on_subsystem_error)
        self.event_bus.subscribe(FatalSubsystemErrorEvent, self._on_fatal_error)
        self.event_bus.subscribe(ControllerErrorEvent, self._on_controller_error)
        self.event_bus.subscribe(ExternalErrorEvent, self._on_external_error)
        self.event_bus.subscribe(SubmoduleErrorEvent, self._on_submodule_error)
        
        # 公共事件 - 硬件控制
        self.event_bus.subscribe(VideoStreamControlEvent, self._on_video_control)
        self.event_bus.subscribe(AudioInputStreamControlEvent, self._on_audio_in_control)
        self.event_bus.subscribe(AudioOutputStreamControlEvent, self._on_audio_out_control)
        
        # 公共事件 - 生命周期控制
        self.event_bus.subscribe(SystemShutdownRequestEvent, self._on_shutdown_request)
        
        # 公共事件 - 子模块热重载
        self.event_bus.subscribe(SubmoduleReloadRequestEvent, self._on_submodule_reload_request)
        
        # 私有事件 - 内部控制
        self.event_bus.subscribe(SubmoduleRestartRequestEvent, self._on_submodule_restart_request)
        self.logger.debug("Event subscriptions completed")

    def _run_initializers(self):
        '''
        :brief 运行核心初始化流程
        '''
        self.logger.info("Running core initializers...")
        initialize_all(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
        )
        self.logger.info("Core initializers completed.")
        
        # 设置系统初始化状态
        self.state_store.set(KEY_SYSTEM_INITIALIZED, True)
        self.logger.debug("System initialization flag set to True")
        
        # 记录模型管理器状态
        model_manager = get_model_manager()
        registered_models = model_manager.get_model_list()
        models_count = len(registered_models)
        
        self.state_store.set(KEY_MODEL_MANAGER_AVAILABLE, True)
        self.state_store.set(KEY_MODEL_MANAGER_INITIALIZED, True)
        self.state_store.set(KEY_MODEL_MANAGER_MODELS_COUNT, models_count)
        self.logger.debug(f"Model manager available, {models_count} models registered")
        
        if registered_models:
            self.logger.info(f"Registered models: {', '.join(registered_models)}")
        else:
            self.logger.info("No models registered yet.")
    
    def setup_hardware(self):
        '''
        :brief 初始化硬件设备
        :desc 检测并初始化摄像头、麦克风、扬声器等硬件设备。
              每个设备独立捕获异常，确保单个设备故障不影响其他设备初始化。
        '''
        self.logger.info("Setting up hardware devices...")
        
        # --- 摄像头 ---
        try:
            self._setup_camera()
        except Exception as exc:
            self.logger.warning(f"Camera setup failed (non-fatal): {exc}")
            self.state_store.set(KEY_HAL_CAMERA_AVAILABLE, False)
            self._publish_controller_error("setup_camera", exc)
        
        # --- 音频设备 ---
        audio_mgr = None
        try:
            audio_mgr = self._setup_audio()
        except Exception as exc:
            self.logger.warning(f"Audio setup failed (non-fatal): {exc}")
            self.state_store.set(KEY_HAL_MICROPHONE_AVAILABLE, False)
            self.state_store.set(KEY_HAL_SPEAKER_AVAILABLE, False)
            self._publish_controller_error("setup_audio", exc)
        finally:
            if audio_mgr:
                audio_mgr.terminate()
        
        # --- 电机驱动器 (MotorDriver) ---
        try:
            self._setup_motor_driver()
        except Exception as exc:
            self.logger.warning(f"MotorDriver setup failed (non-fatal): {exc}")
            self.state_store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, False)
            self._publish_controller_error("setup_motor_driver", exc)
        
        # --- LiDAR 设备 ---
        try:
            self._setup_lidar()
        except Exception as exc:
            self.logger.warning(f"LiDAR setup failed (non-fatal): {exc}")
            self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, False)
            self._publish_controller_error("setup_lidar", exc)
    
    def _setup_camera(self):
        '''
        :brief 初始化摄像头设备
        :desc 从 hal.json 读取视频配置，支持指定设备路径或自动检测。
              测试平台(type=0)跳过摄像头初始化。
        '''
        if self._platform_type == PLATFORM_TEST:
            self.logger.info("Test platform, skipping camera initialization")
            self.state_store.set(KEY_HAL_CAMERA_AVAILABLE, False)
            return
        
        # 从 hal.json 加载视频配置
        video_config = {}
        if self.config_manager:
            try:
                hal_config = self.config_manager.load("hal")
                video_config = hal_config.get("video", {})
            except FileNotFoundError:
                self.logger.debug("HAL config not found, using camera defaults")
        
        width = video_config.get("width", 640)
        height = video_config.get("height", 480)
        fps = video_config.get("fps", 30)
        device = video_config.get("device", None)
        
        # 优先使用配置指定的设备
        if device is not None:
            self.logger.info(f"Using configured camera device: {device}, {width}x{height}@{fps}")
            self.camera = Camera(device_id=device, width=width, height=height, fps=fps)
            self.state_store.set(KEY_HAL_CAMERA_AVAILABLE, True)
        else:
            # 自动检测
            cameras = VideoDeviceManager.list_devices()
            self.logger.debug(f"Found {len(cameras)} camera device(s)")
            if cameras:
                cam_info = cameras[0]
                self.logger.info(f"Selected Camera: {cam_info['name']}")
                self.camera = Camera(device_id=cam_info['id'], width=width, height=height, fps=fps)
                self.state_store.set(KEY_HAL_CAMERA_AVAILABLE, True)
            else:
                self.logger.warning("No camera found.")
                self.state_store.set(KEY_HAL_CAMERA_AVAILABLE, False)
    
    def _setup_audio(self) -> Optional[Any]:
        '''
        :brief 初始化音频设备
        :desc 从 hal.json 读取音频配置，支持指定设备或自动检测
        :return: AudioDeviceManager 实例（调用方负责 terminate）
        '''
        # 从 hal.json 加载音频配置
        audio_config = {}
        if self.config_manager:
            try:
                hal_config = self.config_manager.load("hal")
                audio_config = hal_config.get("audio", {})
            except FileNotFoundError:
                self.logger.debug("HAL config not found, using audio defaults")
        
        sample_rate = audio_config.get("sample_rate", 44100)
        channels = audio_config.get("channels", 1)
        chunk_size = audio_config.get("chunk_size", 1024)
        preferred_input = audio_config.get("input_device", None)
        preferred_output = audio_config.get("output_device", None)
        
        audio_mgr = AudioDeviceManager()
        input_devices = audio_mgr.list_input_devices()
        output_devices = audio_mgr.list_output_devices()
        self.logger.debug(f"Found {len(input_devices)} input device(s), {len(output_devices)} output device(s)")
        
        # 音频输入
        if input_devices:
            # 优先匹配配置中指定的设备
            mic_info = input_devices[0]
            if preferred_input:
                for dev in input_devices:
                    if dev.id == preferred_input or dev.name == preferred_input:
                        mic_info = dev
                        break
            
            self.logger.info(f"Selected Mic: {mic_info.name}")
            rate = int(mic_info.extra.get('rate', sample_rate))
            self.mic = AudioInput(device_id=mic_info.id, sample_rate=rate, channels=channels, chunk_size=chunk_size)
            self.state_store.set(KEY_HAL_MICROPHONE_AVAILABLE, True)
        else:
            self.logger.warning("No microphone found.")
            self.state_store.set(KEY_HAL_MICROPHONE_AVAILABLE, False)
            
        # 音频输出
        if output_devices:
            spk_info = output_devices[0]
            if preferred_output:
                for dev in output_devices:
                    if dev.id == preferred_output or dev.name == preferred_output:
                        spk_info = dev
                        break
            
            self.logger.info(f"Selected Speaker: {spk_info.name}")
            output_rate = audio_config.get("output_sample_rate", None)
            if output_rate:
                rate = int(output_rate)
            else:
                rate = int(spk_info.extra.get('rate', sample_rate))
            self.speaker = AudioOutput(device_id=spk_info.id, sample_rate=rate, channels=channels, chunk_size=chunk_size)
            self.state_store.set(KEY_HAL_SPEAKER_AVAILABLE, True)
        else:
            self.logger.warning("No speaker found.")
            self.state_store.set(KEY_HAL_SPEAKER_AVAILABLE, False)
        
        return audio_mgr
    
    def _setup_motor_driver(self):
        '''
        :brief 初始化电机驱动器
        :desc 根据 hal.json 配置初始化 MotorDriver。
              测试平台(0)跳过，小车(1)使用 /dev/rrc，小狗(2)自动探测 /dev/ttyUSB0-2
        '''
        # 测试平台不初始化电机
        if self._platform_type == PLATFORM_TEST:
            self.logger.info("Test platform, skipping MotorDriver initialization")
            self.state_store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, False)
            return
        
        # 检查 MotorDriver 是否可用
        if MotorDriver is None:
            self.logger.info("MotorDriver not available on this platform")
            self.state_store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, False)
            return
        
        try:
            # 从 hal.json 加载串口设置
            motor_config = {}
            if self.config_manager:
                try:
                    hal_config = self.config_manager.load("hal")
                    motor_config = hal_config.get("motor", {})
                except FileNotFoundError:
                    self.logger.debug("HAL config not found, using defaults")
            
            port = motor_config.get("device", "/dev/rrc")
            baudrate = motor_config.get("baudrate", 1000000)
            
            # 构建候选设备列表
            candidate_ports = [port]
            
            platform_name = PLATFORM_NAMES.get(self._platform_type, "unknown")
            
            # 依次尝试候选设备
            for try_port in candidate_ports:
                self.logger.info(f"Initializing MotorDriver ({platform_name}): device={try_port}, baudrate={baudrate}")
                try:
                    self.motor_driver = MotorDriver(device=try_port, baudrate=baudrate)
                    self.motor_driver.open()
                    
                    if self.motor_driver.is_connected():
                        self.state_store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, True)
                        self.state_store.set(KEY_HAL_MOTOR_DRIVER_PORT, try_port)
                        self.logger.info(f"MotorDriver initialized successfully on {try_port}")
                        # RES-01: 注入运行时句柄并启动硬件看门狗
                        self._setup_motor_watchdog(motor_config)
                        return
                    else:
                        self.logger.debug(f"MotorDriver on {try_port}: opened but not connected")
                        self.motor_driver.close()
                        self.motor_driver = None
                except Exception as port_err:
                    self.logger.debug(f"MotorDriver on {try_port} failed: {port_err}")
                    if self.motor_driver:
                        try:
                            self.motor_driver.close()
                        except Exception:
                            pass
                    self.motor_driver = None
            
            self.logger.warning(f"MotorDriver: no working device found (tried {candidate_ports})")
            self.state_store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, False)
                
        except Exception as e:
            self.logger.warning(f"Failed to initialize MotorDriver: {e}")
            self.state_store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, False)
            self.motor_driver = None

    def _setup_motor_watchdog(self, motor_config: Dict[str, Any]) -> None:
        '''
        :brief 配置并启动 STM32 硬件看门狗喂狗 (RES-01)
        :desc
            从 hal.json 的 motor.watchdog 段读取参数, 注入 EventBus/StateStore
            后启动周期性喂狗线程; 协议契约见 doc/STM32_WATCHDOG_PROTOCOL.md。
            默认 enabled=true; Windows 开发机可在 hal.json 中关闭。
        :param motor_config: hal.json -> motor 段配置字典
        '''
        if not self.motor_driver:
            return
        wd_cfg = (motor_config or {}).get("watchdog", {}) or {}
        try:
            if hasattr(self.motor_driver, "attach_runtime"):
                self.motor_driver.attach_runtime(
                    event_bus=self.event_bus,
                    state_store=self.state_store,
                )
            if hasattr(self.motor_driver, "configure_watchdog"):
                self.motor_driver.configure_watchdog(
                    enabled=wd_cfg.get("enabled", True),
                    interval_ms=wd_cfg.get("interval_ms", 200),
                    max_failures=wd_cfg.get("max_failures", 5),
                    funcid=wd_cfg.get("funcid", 0x7F),
                )
            if hasattr(self.motor_driver, "start_watchdog"):
                started = self.motor_driver.start_watchdog()
                if started:
                    self.logger.info("MotorDriver watchdog started")
                else:
                    self.logger.info("MotorDriver watchdog not started (disabled or unavailable)")
        except Exception as exc:
            # 看门狗启动失败不影响主流程, 但发布非致命错误事件
            self.logger.warning(f"setup_motor_watchdog failed: {exc}")
            self._publish_controller_error("setup_motor_watchdog", exc)

    def _setup_lidar(self):
        '''
        :brief 初始化 LiDAR 设备
        :desc 根据 hal.json 配置初始化 LiDAR 串口驱动。
              测试平台(0)跳过，小车平台(1)初始化
        '''
        if self._platform_type == PLATFORM_TEST:
            self.logger.info("Test platform, skipping LiDAR initialization")
            self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, False)
            return
        
        if LidarDriver is None:
            self.logger.info("LidarDriver not available on this platform")
            self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, False)
            return
        
        try:
            lidar_config = {}
            if self.config_manager:
                try:
                    hal_config = self.config_manager.load("hal")
                    lidar_config = hal_config.get("lidar", {})
                except FileNotFoundError:
                    self.logger.debug("HAL config not found, using LiDAR defaults")
            
            if not lidar_config.get("enabled", False):
                self.logger.info("LiDAR disabled in config")
                self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, False)
                return
            
            port = lidar_config.get("device", "/dev/ttyUSB0")
            baudrate = lidar_config.get("baudrate", 230400)
            lidar_type = lidar_config.get("type", "MS200")
            
            scan_freq = lidar_config.get("scan_frequency", 10)
            
            self.logger.info(f"Initializing LiDAR: type={lidar_type}, device={port}, baudrate={baudrate}, scan_freq={scan_freq}Hz")
            
            self.lidar = LidarDriver(
                port=port,
                baudrate=baudrate,
                lidar_type=lidar_type,
                scan_frequency=scan_freq,
            )
            
            if self.lidar.open():
                self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, True)
                self.state_store.set(KEY_HAL_LIDAR_DEVICE_PORT, port)
                self.state_store.set(KEY_HAL_LIDAR_TYPE, lidar_type)
                self.lidar.start_scan()
                self.logger.info("LiDAR initialized and scanning")
            else:
                self.logger.warning("LiDAR failed to open")
                self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, False)
                self.lidar = None
                
        except Exception as e:
            self.logger.warning(f"Failed to initialize LiDAR: {e}")
            self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, False)
            self.lidar = None

    def set_camera(self, device_id):
        '''
        :brief 切换摄像头
        '''
        if self.camera:
            self.camera.close()
        self.camera = Camera(device_id=device_id)
        self.logger.info(f"Switched to Camera ID: {device_id}")

    def set_microphone(self, device_id, rate=44100):
        '''
        :brief 切换麦克风
        '''
        if self.mic:
            self.mic.close()
        self.mic = AudioInput(device_id=device_id, sample_rate=rate)
        self.logger.info(f"Switched to Mic ID: {device_id} (Rate: {rate})")

    def set_log_level(self, level: str):
        '''
        :brief 切换日志等级
        :param level: 日志等级，可选值：DEBUG, INFO, WARNING, ERROR, CRITICAL
        '''
        from sub.logger.events import LogLevelChangeEvent
        self.event_bus.publish(LogLevelChangeEvent(level=level.upper()))

    def start(self, skip_startup_notify: bool = False):
        '''
        :brief 启动系统主循环
        :desc 启动后台硬件工作线程，等待控制事件。
        :param skip_startup_notify: 跳过启动播报（测试模式使用）
        '''
        self.logger.debug("Starting system main loop...")
        watchdog = getattr(self, "watchdog_service", None)
        if watchdog is not None:
            watchdog.start()
<<<<<<< HEAD
        resource_guard = getattr(self, "resource_guard", None)
        if resource_guard is not None:
            resource_guard.start()
=======
        offline_service = getattr(self, "offline_mode_service", None)
        if offline_service is not None:
            offline_service.start()
>>>>>>> origin/feature/zhixun-res-08-offline-mode

        # 发布系统启动中事件
        self.event_bus.publish(SystemStartingEvent(reason="main_controller_start"))
        
        self.running = True
        self.state_store.set(KEY_SYSTEM_RUNNING, True)
        self.logger.info("System Started. Waiting for control events...")
        
        # 绑定音频输出流消费者
        self.channels["audio_output"].subscribe(self._play_audio_callback)

        # 启动后台线程来处理硬件IO
        if self.camera:
            self.logger.debug("Starting camera worker thread...")
            t = threading.Thread(target=self._video_worker, name="HAL-Camera", daemon=True)
            self.threads.append(t)
            t.start()
            
        if self.mic:
            self.logger.debug("Starting microphone worker thread...")
            t = threading.Thread(target=self._audio_in_worker, name="HAL-Mic", daemon=True)
            self.threads.append(t)
            t.start()
            
        if self.speaker:
            self.logger.debug("Starting speaker worker thread...")
            t = threading.Thread(target=self._audio_out_worker, name="HAL-Speaker", daemon=True)
            self.threads.append(t)
            t.start()
        
        # 启动监控服务器
        if self.monitor_server:
            try:
                self.monitor_server.start()
            except Exception as e:
                self.logger.warning(f"Failed to start monitor server: {e}")
        
        # 发布系统已启动事件
        self.event_bus.publish(SystemStartedEvent(reason="main_controller_started"))
        self.logger.debug(f"System started with {len(self.threads)} worker thread(s)")

        # 启动提示：蜂鸣器 + TTS
        if not skip_startup_notify:
            self._notify_startup()
    
    def _notify_startup(self):
        '''
        :brief 启动完成提示：蜂鸣器短响 + TTS 播报
        :desc 受 system.json hardware.startup_buzzer_enabled / startup_tts_enabled 控制
        '''
        # 从配置读取启动提示开关
        buzzer_enabled = False  # 默认关闭
        tts_enabled = True
        try:
            if self.config_manager:
                sys_cfg = self.config_manager.load("system")
                hw = sys_cfg.get("hardware", {})
                buzzer_enabled = hw.get("startup_buzzer_enabled", False)
                tts_enabled = hw.get("startup_tts_enabled", True)
        except Exception:
            pass
        
        if buzzer_enabled:
            try:
                if self.motor_driver:
                    self.motor_driver.set_buzzer(1000, 0.3)
            except Exception as e:
                self.logger.debug(f"Startup buzzer skipped: {e}")

        if tts_enabled:
            tts = self.submodules.get("text_to_speech")
            if tts and hasattr(tts, 'start') and hasattr(tts, 'speak'):
                try:
                    tts.start()
                    tts.speak("系统启动成功")
                except Exception as e:
                    self.logger.debug(f"Startup TTS skipped: {e}")

    def run(self):
        '''
        :brief 主循环
        :desc 维持系统运行，周期性输出心跳日志和监控线程存活状态
        '''
        heartbeat_interval = 60.0
        last_heartbeat = time.time()
        
        try:
            while self.running or self._restarting.is_set():
                time.sleep(0.1)
                
                now = time.time()
                if now - last_heartbeat >= heartbeat_interval:
                    last_heartbeat = now
                    self._log_heartbeat(now)
                    self._check_worker_threads()
        except KeyboardInterrupt:
            self.logger.info("Keyboard interrupt in main loop")
    
    def _log_heartbeat(self, now: float):
        '''
        :brief 输出周期性心跳日志
        :param now: 当前时间戳
        '''
        uptime = now - self._start_time
        hours, remainder = divmod(int(uptime), 3600)
        minutes, seconds = divmod(remainder, 60)
        
        thread_count = threading.active_count()
        
        try:
            import psutil
            proc = psutil.Process()
            mem_mb = proc.memory_info().rss / (1024 * 1024)
            mem_str = f", mem={mem_mb:.1f}MB"
        except Exception:
            mem_str = ""
        
        self.logger.info(
            f"[Heartbeat] uptime={hours:02d}:{minutes:02d}:{seconds:02d}, "
            f"pid={os.getpid()}, threads={thread_count}{mem_str}"
        )
    
    def _check_worker_threads(self):
        '''
        :brief 检测关键 worker 线程是否仍存活
        :desc 遍历已注册的工作线程，对已死亡的线程记录警告
        '''
        dead_threads = []
        for t in self.threads:
            if not t.is_alive():
                dead_threads.append(t.name)
        
        if dead_threads:
            self.logger.warning(
                f"[ThreadMonitor] Dead worker threads detected: {dead_threads}"
            )
            # 清理已死亡线程引用
            self.threads = [t for t in self.threads if t.is_alive()]

    def stop(self, reason: str = "normal", detail: str = ""):
        '''
        :brief 停止系统
        :desc 关闭所有硬件设备和线程。
        :param reason: 停止原因 (normal, restart, fatal_error, user_request, exception)
        :param detail: 详细信息
        '''
        self.logger.debug(f"Stopping system... Reason: {reason}, Detail: {detail}")
        # 发布系统停止中事件
        self.event_bus.publish(SystemStoppingEvent(reason=reason, detail=detail))

        resource_guard = getattr(self, "resource_guard", None)
        if resource_guard is not None:
            resource_guard.stop()

        watchdog = getattr(self, "watchdog_service", None)
        if watchdog is not None:
            watchdog.stop()
        offline_service = getattr(self, "offline_mode_service", None)
        if offline_service is not None:
            offline_service.stop()
        
        # 停止 fatal error monitor
        self._fatal_monitor_running = False
        try:
            self._fatal_queue.put(None)  # Sentinel to wake up the monitor thread
        except Exception as e:
            self.logger.warning(f"Failed to send sentinel to fatal monitor: {e}")
        
        # 等待 fatal monitor 线程退出（避免从自身线程 join 导致死锁）
        if (self._fatal_monitor is not None
                and self._fatal_monitor.is_alive()
                and threading.current_thread() != self._fatal_monitor):
            self._fatal_monitor.join(timeout=2.0)
            if self._fatal_monitor.is_alive():
                self.logger.warning("Fatal monitor thread did not stop within timeout")
        
        self.running = False
        self.video_enabled = False
        self.audio_in_enabled = False
        self.audio_out_enabled = False
        
        # 停止监控服务器
        if self.monitor_server:
            try:
                self.monitor_server.stop()
            except Exception as e:
                self.logger.warning(f"Failed to stop monitor server: {e}")
        
        # 解绑音频输出流消费者
        self.channels["audio_output"].unsubscribe(self._play_audio_callback)
        self.logger.debug("Unsubscribed audio output callback")

        self.logger.debug(f"Waiting for {len(self.threads)} worker thread(s) to stop...")
        for t in self.threads:
            t.join(timeout=1.0)
            if t.is_alive():
                self.logger.warning(f"Worker thread '{t.name}' did not stop within timeout")
        
        # 关闭子模块（先于硬件设备关闭）
        self.shutdown_submodules()
        
        self.logger.debug("Closing hardware devices...")
        for device_name, device in [("camera", self.camera), ("microphone", self.mic), ("speaker", self.speaker)]:
            if device:
                try:
                    # dispose() 释放底层资源 (如 PyAudio 实例)，仅在最终关闭时调用
                    if hasattr(device, 'dispose'):
                        device.dispose()
                    else:
                        device.close()
                except Exception as e:
                    self.logger.warning(f"Failed to close {device_name}: {e}")
        
        if self.motor_driver:
            try:
                # RES-01: 关闭流程开头先停止看门狗喂狗 (motor.close() 内部亦会再调一次, 幂等)
                if hasattr(self.motor_driver, "stop_watchdog"):
                    try:
                        self.motor_driver.stop_watchdog()
                    except Exception as wd_exc:
                        self.logger.warning(f"Failed to stop motor watchdog: {wd_exc}")
                self.motor_driver.close()
            except Exception as e:
                self.logger.warning(f"Failed to close motor driver: {e}")
        
        if self.lidar:
            try:
                self.lidar.stop_scan()
                self.lidar.close()
            except Exception as e:
                self.logger.warning(f"Failed to close LiDAR: {e}")
        
        self.camera = None
        self.mic = None
        self.speaker = None
        self.motor_driver = None
        self.lidar = None
        self.threads = []
        
        # 更新系统状态
        self.state_store.set(KEY_SYSTEM_RUNNING, False)
        self.state_store.set(KEY_SYSTEM_VIDEO_ENABLED, False)
        self.state_store.set(KEY_SYSTEM_AUDIO_IN_ENABLED, False)
        self.state_store.set(KEY_SYSTEM_AUDIO_OUT_ENABLED, False)
        self.state_store.set(KEY_HAL_MOTOR_DRIVER_AVAILABLE, False)
        self.state_store.set(KEY_HAL_LIDAR_AVAILABLE, False)
        
        self.logger.info(f"System Stopped. Reason: {reason}")
        
        # 发布系统已停止事件
        self.event_bus.publish(SystemStoppedEvent(reason=reason, detail=detail))

    # --- Event Handlers ---

    def _publish_controller_error(self, context: str, exc: Exception):
        '''
        :brief 统一发布主控错误事件
        '''
        detail = traceback.format_exc()
        try:
            self.event_bus.publish(
                ControllerErrorEvent(
                    source="MainController",
                    context=context,
                    message=str(exc),
                    detail=detail,
                )
            )
        except Exception:
            self.logger.exception("Failed to publish ControllerErrorEvent")

    def _on_fatal_error(self, event: FatalSubsystemErrorEvent):
        '''
        :brief 接收致命错误事件，交由专用线程处理
        '''
        # 更新错误计数和时间
        error_count = self.state_store.get(KEY_MAIN_FATAL_ERROR_COUNT, 0) + 1
        self.state_store.set(KEY_MAIN_FATAL_ERROR_COUNT, error_count)
        self.state_store.set(KEY_MAIN_LAST_ERROR_TIME, time.time())
        self._evaluate_safe_mode_policy(error_count, event)

        self._fatal_queue.put(event)

    def _on_submodule_restart_request(self, event: SubmoduleRestartRequestEvent):
        '''
        :brief 处理子模块重启请求
        :desc 使用滑动窗口计数器（RestartCounter）替代旧的永不归零累加：
              在 RESTART_WINDOW_SECONDS 窗口内累计 > MAX_RESTART_ATTEMPTS 才标 failed
        '''
        module_name = event.module_name
        attempt = event.attempt
        
        # 记录到滑动窗口计数器
        window_count = self._restart_counter.record(module_name)
        
        self.logger.warning(
            f"Restart request for module '{module_name}' "
            f"(event.attempt={attempt}, window_count={window_count}/"
            f"{self.MAX_RESTART_ATTEMPTS} in {int(self.RESTART_WINDOW_SECONDS)}s)"
        )
        
        # 同步 StateStore 对外语义（保持 KEY_INTERNAL_RESTART_ATTEMPTS 字段不变）
        self.state_store.set(KEY_INTERNAL_RESTART_ATTEMPTS, self._restart_counter.snapshot())
        
        # 检查是否超过窗口内最大重启次数
        if self._restart_counter.is_exceeded(module_name, self.MAX_RESTART_ATTEMPTS):
            self.logger.error(
                f"Module '{module_name}' exceeded max restart attempts "
                f"({self.MAX_RESTART_ATTEMPTS}) within {int(self.RESTART_WINDOW_SECONDS)}s window"
            )
            if self._safe_mode_enabled:
                reason = f"restart_threshold:{module_name}:{window_count}"
                if window_count >= self._safe_after_fatal_count:
                    self._transition_system_mode(SYSTEM_MODE_SAFE, reason)
                elif window_count >= self._degraded_after_fatal_count:
                    self._transition_system_mode(SYSTEM_MODE_DEGRADED, reason)
            self._update_submodule_status(module_name, "failed")
            return
        
        # 执行子模块重启
        self._update_submodule_status(module_name, "restarting")
        
        def _do_restart():
            try:
                # 关闭旧实例
                with self._submodule_lock:
                    old_instance = self.submodules.get(module_name)
                    old_config = self.submodule_configs.get(module_name, {})
                
                if old_instance:
                    try:
                        self._unregister_watchdog_submodule(module_name)
                        if hasattr(old_instance, 'shutdown'):
                            old_instance.shutdown()
                    except Exception as e:
                        self.logger.warning(f"Error shutting down module '{module_name}': {e}")
                
                # 重新加载
                with self._submodule_lock:
                    self.submodules.pop(module_name, None)
                    self.submodule_configs.pop(module_name, None)
                
                self._load_and_init_submodule(module_name, old_config)
                self._update_submodule_status(module_name, "running")
                self.logger.info(f"Module '{module_name}' restarted successfully (attempt {attempt})")
                # 启动稳定运行定时器：若 STABLE_RUNTIME_THRESHOLD_SECONDS 内无新重启，清零计数
                self._schedule_stable_reset(module_name)
            except Exception as e:
                self.logger.error(f"Failed to restart module '{module_name}': {e}")
                self._update_submodule_status(module_name, "error")
        
        # 异步执行重启（避免阻塞事件总线）
        restart_thread = threading.Thread(
            target=_do_restart,
            name=f"Restart-{module_name}",
            daemon=True
        )
        restart_thread.start()
    
    def _schedule_stable_reset(self, module_name: str):
        '''
        :brief 安排"稳定运行后清零计数"的延迟任务
        :desc 若 STABLE_RUNTIME_THRESHOLD_SECONDS 内未触发新的重启请求，
              视为模块已恢复稳定，清空其窗口计数；同步 StateStore
        :param module_name: 模块名
        '''
        with self._stable_reset_lock:
            old_timer = self._stable_reset_timers.pop(module_name, None)
            if old_timer is not None:
                try:
                    old_timer.cancel()
                except Exception:
                    pass
            
            def _do_reset():
                try:
                    self._restart_counter.reset(module_name)
                    self.state_store.set(
                        KEY_INTERNAL_RESTART_ATTEMPTS,
                        self._restart_counter.snapshot()
                    )
                    self.logger.info(
                        f"[Resilience] Module '{module_name}' stable for "
                        f"{int(self.STABLE_RUNTIME_THRESHOLD_SECONDS)}s, restart counter reset"
                    )
                except Exception as e:
                    self.logger.warning(f"[Resilience] Stable reset failed for '{module_name}': {e}")
                finally:
                    with self._stable_reset_lock:
                        self._stable_reset_timers.pop(module_name, None)
            
            timer = threading.Timer(self.STABLE_RUNTIME_THRESHOLD_SECONDS, _do_reset)
            timer.name = f"StableReset-{module_name}"
            timer.daemon = True
            self._stable_reset_timers[module_name] = timer
            timer.start()
    
    def _on_submodule_reload_request(self, event: SubmoduleReloadRequestEvent):
        '''
        :brief 处理子模块热重载请求事件
        :param event: 热重载请求事件
        '''
        module_name = event.module_name
        self.logger.info(f"Received reload request for module '{module_name}'")
        
        # 异步执行重载（避免阻塞事件总线）
        reload_thread = threading.Thread(
            target=self.reload_submodule,
            args=(module_name,),
            name=f"Reload-{module_name}",
            daemon=True
        )
        reload_thread.start()

    def _update_submodule_status(self, module_name: str, status: str):
        '''
        :brief 更新子模块状态
        :param module_name: 模块名称
        :param status: 状态 (running, stopped, error, restarting, failed)
        '''
        submodules_status = self.state_store.get(KEY_INTERNAL_SUBMODULES_STATUS, {})
        submodules_status[module_name] = status
        self.state_store.set(KEY_INTERNAL_SUBMODULES_STATUS, submodules_status)

    def get_uptime(self) -> float:
        '''
        :brief 获取系统运行时间
        :return: 运行时间（秒）
        '''
        uptime = time.time() - self._start_time
        self.state_store.set(KEY_INTERNAL_UPTIME, uptime)
        return uptime

    def _on_subsystem_error(self, event: SubsystemErrorEvent):
        '''
        :brief 处理子模块错误事件
        '''
        self.logger.error(
            f"[SubsystemError] Module: {event.module} | "
            f"Message: {event.message}"
        )
        if event.detail:
            self.logger.debug(f"Error detail:\n{event.detail}")

    def _on_submodule_error(self, event: SubmoduleErrorEvent):
        '''
        :brief 处理非致命子模块错误事件（集中日志）
        '''
        self.logger.warning(
            f"[SubmoduleError] Module: {event.module_name} | "
            f"Type: {event.error_type} | "
            f"Message: {event.error_message} | "
            f"Recoverable: {event.recoverable}"
        )

    def _on_controller_error(self, event: ControllerErrorEvent):
        '''
        :brief 处理主控错误事件
        '''
        self.logger.error(
            f"[ControllerError] Source: {event.source} | "
            f"Context: {event.context} | "
            f"Message: {event.message}"
        )
        if event.detail:
            self.logger.debug(f"Error detail:\n{event.detail}")

    def _on_external_error(self, event: ExternalErrorEvent):
        '''
        :brief 处理外部依赖错误事件
        '''
        self.logger.error(
            f"[ExternalError] Provider: {event.provider} | "
            f"Message: {event.message}"
        )
        if event.detail:
            self.logger.debug(f"Error detail:\n{event.detail}")

    def _on_shutdown_request(self, event: SystemShutdownRequestEvent):
        '''
        :brief 处理系统关闭请求事件
        '''
        self.logger.debug(f"Processing shutdown request: graceful={event.graceful}, timeout={event.timeout}s")
        self.logger.info(
            f"Received shutdown request. Reason: {event.reason} | "
            f"Graceful: {event.graceful} | Timeout: {event.timeout}s"
        )
        
        # 设置关闭标志
        self.state_store.set(KEY_MAIN_SHUTDOWN_REQUESTED, True)
        
        if event.graceful:
            # 优雅关闭：给子模块时间清理
            self.stop(reason="user_request", detail=event.detail)
        else:
            # 强制关闭
            self.running = False
            self.stop(reason="user_request", detail="Force shutdown")

    def _fatal_monitor_loop(self):
        '''
        :brief 专用线程处理致命错误：播报错误码、推送后端、尝试重启
        '''
        while self._fatal_monitor_running:
            try:
                event = self._fatal_queue.get(timeout=1.0)
                if event is None:  # Sentinel — exit
                    break
            except Empty:
                continue

            error_code = getattr(event, 'error_code', '') or 'E0000'
            self.logger.critical(
                f"[{error_code}] Fatal subsystem error [{event.module}] "
                f"{event.message} | {event.detail}"
            )

            # TTS 语音播报错误码
            self._announce_error(error_code, event.module)

            # MQTT 推送错误到后端
            self._push_error_to_backend(error_code, event)

            if self.get_system_mode() == SYSTEM_MODE_SAFE:
                self.logger.critical("[SafeMode] SAFE mode active; suppressing fatal-triggered restart loop")
                continue

            self._restart_system()

    def _announce_error(self, error_code: str, module: str):
        '''
        :brief 通过 TTS 播报致命错误
        :param error_code: 错误码
        :param module: 出错模块名
        '''
        try:
            from sub.text_to_speech.events import TTSRequestEvent
            self.event_bus.publish(TTSRequestEvent(
                source="MainController",
                text=f"系统错误，错误码 {error_code}，模块 {module}",
                priority=100
            ))
        except Exception:
            self.logger.warning(f"TTS unavailable for error announcement: {error_code}")

    def _push_error_to_backend(self, error_code: str, event):
        '''
        :brief 通过 MQTT 推送致命错误到后端
        :param error_code: 错误码
        :param event: 错误事件对象
        '''
        try:
            from sub.mqtt_client.events import TelemetryPublishEvent
            self.event_bus.publish(TelemetryPublishEvent(
                source="MainController",
                topic_suffix="events/error",
                payload={
                    "error_code": error_code,
                    "module": getattr(event, 'module', ''),
                    "message": getattr(event, 'message', ''),
                    "detail": getattr(event, 'detail', ''),
                    "timestamp": getattr(event, 'timestamp', 0),
                },
                qos=1,
            ))
        except Exception:
            self.logger.warning(f"MQTT unavailable for error push: {error_code}")

    def _restart_system(self):
        '''
        :brief 停止并重启系统
        :desc 使用 _restarting 标志防止主循环在 stop/start 之间退出（竞态修复）
        '''
        if not self._restart_lock.acquire(blocking=False):
            self.logger.warning("Restart already in progress; skipping duplicate request.")
            return

        try:
            # 设置重启标志，防止主循环在 stop() 设 running=False 后退出
            self._restarting.set()
            
            error_count = self.state_store.get(KEY_MAIN_FATAL_ERROR_COUNT, 0)
            restart_attempts = self.state_store.get(KEY_INTERNAL_RESTART_ATTEMPTS, {})
            total_restarts = sum(restart_attempts.values())
            
            # 发布系统重启中事件
            self.event_bus.publish(SystemRestartingEvent(
                reason="fatal_error",
                detail="System restarting due to fatal error",
                error_count=error_count,
                restart_attempt=total_restarts + 1
            ))
            
            self.logger.warning("Restarting system due to fatal error...")
            self.stop(reason="restart", detail="Fatal error triggered restart")
            
            # Re-enable fatal monitor (stop() disables it, but we're still on this thread)
            self._fatal_monitor_running = True
            # 清空可能残留的旧事件（包括 stop() 放入的 sentinel）
            while True:
                try:
                    self._fatal_queue.get_nowait()
                except Empty:
                    break
            
            self.setup_hardware()
            self.initialize_submodules()
            self.start()
            self.logger.info("System restart completed.")
            
            # 发布系统已重启事件
            self.event_bus.publish(SystemRestartedEvent(
                reason="fatal_error",
                detail="System successfully restarted",
                success=True
            ))
        except Exception as exc:
            self.logger.exception(f"System restart failed: {exc}")
            # 发布重启失败事件
            self.event_bus.publish(SystemRestartedEvent(
                reason="fatal_error",
                detail=f"System restart failed: {exc}",
                success=False
            ))
        finally:
            # 无论成功失败，清除重启标志
            self._restarting.clear()
            self._restart_lock.release()

    def _on_stream_subscriber_change(self, channel_name: str, count: int):
        '''
        :brief StreamChannel 订阅者数量变化回调
        :desc 当视频/音频通道的订阅者数量变化时，自动启停对应硬件设备
        :param channel_name: 通道名称
        :param count: 当前订阅者数量
        '''
        if channel_name == "video_stream":
            if count > 0 and not self._video_enabled.is_set():
                if not self.state_store.get(KEY_HAL_CAMERA_AVAILABLE, False):
                    self.logger.debug(f"[AutoStream] video_stream has {count} subscriber(s), but camera not available — skipping")
                    return
                self.logger.info(f"[AutoStream] video_stream has {count} subscriber(s), auto-starting camera")
                self.video_enabled = True
                self.state_store.set(KEY_SYSTEM_VIDEO_ENABLED, True)
            elif count == 0 and self._video_enabled.is_set():
                self.logger.info("[AutoStream] video_stream has no subscribers, auto-stopping camera")
                self.video_enabled = False
                self.state_store.set(KEY_SYSTEM_VIDEO_ENABLED, False)
        elif channel_name == "audio_input":
            if count > 0 and not self._audio_in_enabled.is_set():
                self.logger.info(f"[AutoStream] audio_input has {count} subscriber(s), auto-starting microphone")
                self.audio_in_enabled = True
                self.state_store.set(KEY_SYSTEM_AUDIO_IN_ENABLED, True)
            elif count == 0 and self._audio_in_enabled.is_set():
                self.logger.info("[AutoStream] audio_input has no subscribers, auto-stopping microphone")
                self.audio_in_enabled = False
                self.state_store.set(KEY_SYSTEM_AUDIO_IN_ENABLED, False)

    def _on_video_control(self, event: VideoStreamControlEvent):
        '''
        :brief 处理视频流控制事件（手动覆盖）
        :desc 通常不需要手动控制——视频流由 StreamChannel 订阅者自动驱动。
              此处理器用于手动覆盖场景。
        '''
        self.logger.debug(f"Received manual video control event: action={event.action}")
        if event.action == "start":
            self.logger.info(f"Starting Video Stream ({event.width}x{event.height} @ {event.fps}fps)")
            # 可以在这里重新配置摄像头参数
            if self.camera:
                self.camera.width = event.width
                self.camera.height = event.height
                self.camera.fps = event.fps
            self.video_enabled = True
            self.state_store.set(KEY_SYSTEM_VIDEO_ENABLED, True)
        elif event.action == "stop":
            self.logger.info("Stopping Video Stream")
            self.video_enabled = False
            self.state_store.set(KEY_SYSTEM_VIDEO_ENABLED, False)

    def _on_audio_in_control(self, event: AudioInputStreamControlEvent):
        '''
        :brief 处理音频输入流控制事件（手动覆盖）
        :desc 通常不需要手动控制——音频输入流由 StreamChannel 订阅者自动驱动。
              此处理器用于手动覆盖场景。
        '''
        self.logger.debug(f"Received manual audio input control event: action={event.action}")
        if event.action == "start":
            self.logger.info("Starting Audio Input")
            self.audio_in_enabled = True
            self.state_store.set(KEY_SYSTEM_AUDIO_IN_ENABLED, True)
        elif event.action == "stop":
            self.logger.info("Stopping Audio Input")
            self.audio_in_enabled = False
            self.state_store.set(KEY_SYSTEM_AUDIO_IN_ENABLED, False)

    def _on_audio_out_control(self, event: AudioOutputStreamControlEvent):
        '''
        :brief 处理音频输出流控制事件
        '''
        self.logger.debug(f"Received audio output control event: action={event.action}")
        if event.action == "start":
            self.logger.info("Starting Audio Output")
            self.audio_out_enabled = True
            self.state_store.set(KEY_SYSTEM_AUDIO_OUT_ENABLED, True)
        elif event.action == "stop":
            self.logger.info("Stopping Audio Output")
            self.audio_out_enabled = False
            self.state_store.set(KEY_SYSTEM_AUDIO_OUT_ENABLED, False)

    # --- Workers ---

    def _video_worker(self):
        '''
        :brief 视频采集工作线程
        '''
        channel = self.channels.get("video_stream")
        if not channel:
            return

        try:
            while self.running:
                camera = self.camera  # Re-read each iteration (may become None during stop)
                if camera is None:
                    time.sleep(0.1)
                    continue
                if self._video_enabled.wait(timeout=0.1):
                    if not camera.is_open:
                        if not camera.open():
                            time.sleep(1)
                            continue
                    
                    ret, frame = camera.read()
                    if ret:
                        channel.publish(frame)
                    time.sleep(0.03)
                else:
                    if camera.is_open:
                        camera.close()
        except Exception as exc:
            self._publish_controller_error("video_worker", exc)

    def _audio_in_worker(self):
        '''
        :brief 音频采集工作线程
        :desc 仅在 audio_in_enabled 激活时才打开/关闭麦克风，
              避免影响子模块直接使用 HAL 麦克风设备
        '''
        channel = self.channels.get("audio_input")
        if not channel:
            return

        # 追踪本线程是否主动打开了麦克风
        opened_by_worker = False
        try:
            while self.running:
                mic = self.mic  # Re-read each iteration (may become None during stop)
                if mic is None:
                    time.sleep(0.1)
                    continue
                if self._audio_in_enabled.wait(timeout=0.1):
                    if not mic.is_open:
                        if not mic.open():
                            time.sleep(1)
                            continue
                        opened_by_worker = True
                    
                    data = mic.read()
                    if data:
                        channel.publish(data)
                else:
                    # 仅关闭本线程打开的麦克风
                    if opened_by_worker and mic.is_open:
                        mic.close()
                        opened_by_worker = False
        except Exception as exc:
            self._publish_controller_error("audio_in_worker", exc)

    def _audio_out_worker(self):
        '''
        :brief 音频播放工作线程
        :desc 监听 audio_out_enabled 标志, 自动管理 speaker 开关。
              speaker.open() 连续失败 3 次后停止重试, 避免日志刷屏。
        '''
        MAX_OPEN_FAILURES = 3
        try:
            while self.running:
                speaker = self.speaker  # Re-read each iteration (may become None during stop)
                if speaker is None:
                    time.sleep(0.1)
                    continue
                if self._audio_out_enabled.wait(timeout=0.1):
                    if not speaker.is_open:
                        if self._speaker_open_failures >= MAX_OPEN_FAILURES:
                            time.sleep(1.0)
                            continue
                        if not speaker.open():
                            self._speaker_open_failures += 1
                            if self._speaker_open_failures >= MAX_OPEN_FAILURES:
                                self.logger.error(
                                    f"[HAL-Speaker] 连续 {MAX_OPEN_FAILURES} 次打开失败, "
                                    "停止自动重试")
                        else:
                            self._speaker_open_failures = 0
                else:
                    if speaker.is_open:
                        speaker.close()
        except Exception as exc:
            self._publish_controller_error("audio_out_worker", exc)

    def _play_audio_callback(self, data):
        '''
        :brief 音频播放回调（从 audio_output StreamChannel 接收数据）
        :desc 直接将原始 PCM 数据传给 AudioOutput，由其统一处理重采样。
              不在此处重采样，避免与 AudioOutput.write() 中的重采样重复。
        '''
        try:
            if not self.audio_out_enabled:
                self.logger.debug("[AudioCB] 音频输出未启用，丢弃数据")
                return
            if not self.speaker:
                self.logger.warning("[AudioCB] Speaker 设备不可用，丢弃数据")
                return
            if not self.speaker.is_open:
                self.logger.info("[AudioCB] Speaker 未打开，正在打开...")
                if not self.speaker.open():
                    self.logger.error("[AudioCB] Speaker 打开失败")
                    return

            result = self.speaker.write(data)
            if not result:
                self.logger.warning(f"[AudioCB] Speaker.write() 返回 False, 数据大小: {len(data)} bytes")
            else:
                self.logger.debug(f"[AudioCB] 播放音频数据: {len(data)} bytes")
        except Exception as exc:
            self._publish_controller_error("play_audio_callback", exc)
