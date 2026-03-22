'''
:brief 主程序入口
:desc 实例化 MainController 并启动系统，支持 --init / --test / --upload / --debug 模式

:author k1d
:date 2025/12/27
:version 2.1.0
:history
    2.1.0 - 2026/03/23
        :brief --init 依赖检查支持平台感知，区分未安装与平台不支持；增加 tflite_runtime 检查
    2.0.0 - 2026/03/22
        :brief 添加 --debug 参数, debug 模式自动启用 Monitor 服务
    1.9.0 - 2026/03/22
        :brief 启动时首行输出项目版本号, 从 CHANGELOG 动态读取
    1.8.0 - 2026/05/19
        :brief --upload 支持 --secret-id/--secret-key 传递凭证
    1.7.0 - 2026/05/19
        :brief 添加 --upload 参数，配合 --init 上传模型到腾讯云 COS
    1.6.0 - 2026/03/21
        :brief 添加进程退出诊断: atexit/excepthook/threading.excepthook/日志flush
    1.5.0 - 2026/03/20
        :brief 添加 --test 参数，支持 TTS/ASR/Controller 硬件功能测试
    1.4.0 - 2026/03/20
        :brief 添加 --enable-reset-env 参数，配合 --init 重新从 .env 导入配置
    1.3.1 - 2026/03/20
        :brief --init 依赖检查列表增加 seaborn
    1.3.0 - 2026/03/20
        :brief 添加 --init CLI 参数，支持首次初始化（依赖检查、模型下载）
    1.2.0 - 2026/07/13
        :brief 添加 SIGTERM/SIGINT 信号处理，支持 Docker 优雅关闭
    1.1.0 - 2026/03/15
        :brief 优化启动逻辑，确保工作目录为 src/
    1.0.0 - 2025/12/27
        :brief 初始版本
'''
import argparse
import atexit
import importlib
import json
import logging
import os
import signal
import sys
import threading
import traceback
from pathlib import Path

# 确保工作目录和模块搜索路径为 src/
_SRC_DIR = Path(__file__).resolve().parent
os.chdir(_SRC_DIR)
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core import MainController


def _get_project_version() -> str:
    '''
    :brief 从 CHANGELOG 读取项目版本号
    :return 版本号字符串, 读取失败返回 "unknown"
    '''
    changelog = Path(__file__).resolve().parent.parent / "CHANGELOG"
    try:
        for line in changelog.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith(":version"):
                return line.split(maxsplit=1)[1].strip()
    except Exception:
        pass
    return "unknown"

# 首次初始化模式需要检查的依赖包：(import 名, 显示名, 平台限制)
# 平台限制: None=全平台, "exclude_aarch64"=aarch64 排除, "aarch64_only"=仅 aarch64
_REQUIRED_PACKAGES = [
    ("torch",      "PyTorch",       None),
    ("whisper",    "OpenAI Whisper", None),
    ("cv2",        "OpenCV",        None),
    ("piper",      "Piper TTS",     None),
    ("librosa",    "librosa",       None),
    ("numpy",      "NumPy",         None),
    ("pyaudio",    "PyAudio",       None),
    ("serial",     "pyserial",      None),
    ("fastapi",    "FastAPI",       None),
    ("mediapipe",  "MediaPipe",     "exclude_aarch64"),
    ("tflite_runtime", "TFLite Runtime", "aarch64_only"),
    ("seaborn",    "seaborn",       None),
]


def _check_dependencies(logger) -> int:
    '''
    :brief 检查关键依赖包是否可用，区分平台不支持与真正缺失
    :param logger: Logger 实例
    :return 缺失包数量（不含平台排除项）
    '''
    import platform as _plat
    arch = _plat.machine()
    is_aarch64 = arch == "aarch64"

    logger.info("[Init] ===== 依赖检查 =====")
    missing = 0
    for mod_name, display_name, constraint in _REQUIRED_PACKAGES:
        # 平台排除判断
        if constraint == "exclude_aarch64" and is_aarch64:
            logger.info(f"[Init]   ⊘ {display_name} ({mod_name}) — 平台不支持 ({arch})，已跳过")
            continue
        if constraint == "aarch64_only" and not is_aarch64:
            continue
        try:
            importlib.import_module(mod_name)
            logger.info(f"[Init]   ✓ {display_name} ({mod_name})")
        except ImportError:
            logger.warning(f"[Init]   ✗ {display_name} ({mod_name}) — 未安装")
            missing += 1
    if missing:
        logger.warning(f"[Init] {missing} 个依赖包缺失，部分功能可能不可用")
    else:
        logger.info("[Init] 所有依赖包均已就绪")
    return missing


def _reset_env_imported():
    '''
    :brief 重置 system.json 中的 env_imported 标记
    :desc 使下次 EnvBootstrap 重新从 .env 读取配置
    '''
    from config import CONFIG_PATH
    system_file = CONFIG_PATH / "system.json"
    if system_file.exists():
        config = json.loads(system_file.read_text(encoding="utf-8"))
        config["env_imported"] = False
        system_file.write_text(json.dumps(config, indent=4, ensure_ascii=False), encoding="utf-8")


def _run_init_mode() -> int:
    '''
    :brief 执行首次初始化流程：依赖检查 → 模型下载 → 状态汇总
    :return 退出码，0=成功，1=存在模型验证失败
    '''
    from core.init.model import INIT_CONFIG_FILE

    # ── 1. 强制 first_start=True，让 MainController 初始化时触发完整模型下载 ──
    if INIT_CONFIG_FILE.exists():
        config = json.loads(INIT_CONFIG_FILE.read_text(encoding="utf-8"))
    else:
        config = {}
    config["first_start"] = True
    INIT_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    INIT_CONFIG_FILE.write_text(json.dumps(config, indent=4), encoding="utf-8")

    # ── 2. 创建 MainController（触发核心初始化 + 模型下载） ──
    main = MainController()
    logger = main.logger
    logger.info("[Init] ===== 首次初始化模式 =====")

    # ── 3. 依赖检查 ──
    _check_dependencies(logger)

    # ── 4. 模型状态汇总 ──
    from core.ModelManager import get_model_manager
    mgr = get_model_manager()
    models = mgr.get_model_list()

    logger.info("[Init] ===== 模型状态 =====")
    failed = 0
    if not models:
        logger.warning("[Init] 没有已注册的模型")
    else:
        for name in models:
            ok = mgr.verify_model(name)
            info = mgr.get_model_info(name)
            size = info.get("default_size", "?") if info else "?"
            status = "✓ 就绪" if ok else "✗ 失败"
            if not ok:
                failed += 1
            logger.info(f"[Init]   {status}  {name} (size={size})")

    # ── 5. 汇总 ──
    if failed:
        logger.error(f"[Init] 初始化完成，{failed} 个模型验证失败")
    else:
        logger.info("[Init] 初始化完成，所有模型已就绪")

    main.stop(reason="init_complete", detail="Init mode finished")
    return 1 if failed else 0


def _parse_args() -> argparse.Namespace:
    '''
    :brief 解析命令行参数
    :return argparse.Namespace
    '''
    parser = argparse.ArgumentParser(
        description="AC_FS32 智能机器人控制系统",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="首次初始化模式（下载模型、检查依赖）",
    )
    parser.add_argument(
        "--enable-reset-env",
        action="store_true",
        help="重置 env_imported 标记，从 .env 重新导入配置（需配合 --init 使用）",
    )
    parser.add_argument(
        "--test",
        nargs="?",
        const="full",
        choices=["quick", "full"],
        metavar="{quick,full}",
        help="集成测试模式（quick=快速自检, full=完整测试，默认full）",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="上传模型到腾讯云 COS（需配合 --init 使用，仅 Windows 平台）",
    )
    parser.add_argument(
        "--secret-id", type=str, default=None,
        help="腾讯云 SecretId（配合 --upload 使用，项目所有者可省略）",
    )
    parser.add_argument(
        "--secret-key", type=str, default=None,
        help="腾讯云 SecretKey（配合 --upload 使用，项目所有者可省略）",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="调试模式：自动启用 Monitor 监控服务、设置日志级别为 DEBUG",
    )
    return parser.parse_args()


def _flush_all_loggers():
    '''
    :brief 强制 flush 所有 logger handler，防止退出时日志丢失
    '''
    for handler in logging.root.handlers:
        try:
            handler.flush()
        except Exception:
            pass
    # 遍历所有已注册的 logger
    for name in logging.Logger.manager.loggerDict:
        lg = logging.getLogger(name)
        for handler in lg.handlers:
            try:
                handler.flush()
            except Exception:
                pass


def _install_exit_diagnostics(main_controller=None):
    '''
    :brief 安装进程退出诊断钩子
    :desc 注册 atexit、sys.excepthook、threading.excepthook，
          确保进程异常退出时有完整的诊断日志
    :param main_controller: MainController 实例（可选，用于获取 logger）
    '''
    _logger = main_controller.logger if main_controller else logging.getLogger("main")

    # ── atexit: 记录进程正常退出 ──
    def _on_exit():
        _logger.info("[Exit] atexit handler: Python interpreter is shutting down")
        _logger.info(f"[Exit] Active threads at exit: {threading.active_count()}")
        for t in threading.enumerate():
            _logger.debug(f"[Exit]   Thread: {t.name} (daemon={t.daemon}, alive={t.is_alive()})")
        _flush_all_loggers()

    atexit.register(_on_exit)

    # ── sys.excepthook: 捕获主线程未处理异常 ──
    _original_excepthook = sys.excepthook

    def _global_excepthook(exc_type, exc_value, exc_tb):
        if exc_type is KeyboardInterrupt:
            _logger.info("[Exit] KeyboardInterrupt (Ctrl+C)")
        elif exc_type is SystemExit:
            _logger.info(f"[Exit] SystemExit(code={exc_value.code})")
        else:
            tb_str = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
            _logger.critical(f"[Exit] Unhandled exception in main thread:\n{tb_str}")
        _flush_all_loggers()
        _original_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = _global_excepthook

    # ── threading.excepthook: 捕获后台线程未处理异常 (Python 3.8+) ──
    if hasattr(threading, 'excepthook'):
        def _thread_excepthook(args):
            if args.exc_type is SystemExit:
                _logger.warning(
                    f"[Exit] SystemExit in thread '{args.thread.name if args.thread else '?'}'"
                )
            else:
                tb_str = ''.join(traceback.format_exception(
                    args.exc_type, args.exc_value, args.exc_traceback
                ))
                _logger.critical(
                    f"[Exit] Unhandled exception in thread "
                    f"'{args.thread.name if args.thread else '?'}':\n{tb_str}"
                )
            _flush_all_loggers()

        threading.excepthook = _thread_excepthook

    _logger.debug("[Exit] Exit diagnostics installed (atexit + excepthook + threading.excepthook)")


if __name__ == "__main__":
    __version__ = _get_project_version()
    print(f"AC_FS32 v{__version__}")

    args = _parse_args()

    if args.upload:
        if not args.init:
            print("错误: --upload 需要配合 --init 使用")
            sys.exit(1)
        if sys.platform != 'win32':
            print("错误: --upload 仅在 Windows 平台可用")
            sys.exit(1)
        # 构建 cos_manager.py 命令: 先 init 创建桶, 再 upload
        import subprocess
        cos_script = os.path.join(os.path.dirname(__file__), '..', 'scripts', 'cos_manager.py')
        auth_args = []
        if args.secret_id and args.secret_key:
            auth_args = ['--secret-id', args.secret_id, '--secret-key', args.secret_key]

        # 确保桶存在
        init_cmd = [sys.executable, cos_script, '--init'] + auth_args
        result = subprocess.run(init_cmd, cwd=os.path.dirname(os.path.dirname(__file__)))
        if result.returncode != 0:
            print("错误: COS 桶初始化失败")
            sys.exit(result.returncode)

        # 上传模型
        upload_cmd = [sys.executable, cos_script, '--upload'] + auth_args
        result = subprocess.run(
            upload_cmd,
            cwd=os.path.dirname(os.path.dirname(__file__))
        )
        sys.exit(result.returncode)

    if args.enable_reset_env:
        if not args.init:
            print("错误: --enable-reset-env 需要配合 --init 使用")
            sys.exit(1)
        _reset_env_imported()

    if args.init:
        sys.exit(_run_init_mode())

    main = MainController(debug=args.debug)

    # 安装退出诊断 (atexit + excepthook + threading.excepthook)
    _install_exit_diagnostics(main)

    def _handle_signal(signum, frame):
        sig_name = signal.Signals(signum).name
        main.logger.info(f"[Signal] 收到 {sig_name}，开始优雅关闭...")
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    # --test 模式：启动硬件和子模块后运行测试，然后退出
    if args.test:
        try:
            main.setup_hardware()
            main.initialize_submodules()
            main.start(skip_startup_notify=True)

            from test_runner import TestRunner
            runner = TestRunner(main)
            exit_code = runner.run(args.test)
        except KeyboardInterrupt:
            main.logger.info("Test interrupted")
            exit_code = 1
        except Exception as exc:
            main.logger.exception("Test mode error")
            exit_code = 1
        finally:
            main.shutdown_submodules()
            main.stop(reason="test_complete", detail=f"Test mode: {args.test}")
            _flush_all_loggers()
        sys.exit(exit_code)

    try:
        main.setup_hardware()
        main.initialize_submodules()
        main.start()

        # 主循环
        main.logger.info("System running. Press Ctrl+C to stop.")
        main.run()

    except KeyboardInterrupt:
        main.logger.info("Keyboard interrupt received")
    except SystemExit as e:
        main.logger.info(f"SystemExit received (code={e.code})")
    except BaseException as exc:
        # 捕获 BaseException 而非仅 Exception，覆盖所有异常类型
        main.logger.exception(f"Fatal error (type={type(exc).__name__})")
        main._publish_controller_error("main_startup", exc)
    finally:
        main.logger.info("Shutting down...")
        main.shutdown_submodules()
        main.stop(reason="shutdown", detail="Normal shutdown")
        main.logger.info("Stopped")
        _flush_all_loggers()


