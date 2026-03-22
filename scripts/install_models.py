#!/usr/bin/env python3
'''
:brief 模型统一下载脚本
:desc
    一键下载所有 AI 模型，支持选择性下载和验证。
    支持的模型:
      - Whisper (语音识别) — OpenAI 自动缓存下载
      - Piper (语音合成) — HuggingFace 下载 .onnx + .json
      - YOLOv5 (目标检测) — GitHub Release 下载 .pt
      - NanoTrack (目标跟踪) — GitHub 下载 backbone + head .onnx

    下载源优先级 (默认):
      1. 腾讯云 COS 公有读 URL (如已配置)
      2. 原始源 (GitHub/HuggingFace/OpenAI) — 回退

    使用方法:
      python scripts/install_models.py              # 下载全部 (COS 优先)
      python scripts/install_models.py --only whisper piper  # 仅下载指定模型
      python scripts/install_models.py --verify      # 下载后加载验证
      python scripts/install_models.py --status      # 仅检查状态
      python scripts/install_models.py --prefer-original  # 跳过 COS, 使用原始源

:author AI
:date 2026/03/22
:version 1.3.0
:history
    1.3.0 - 2026/03/22
        :brief COS 配置路径迁移至 config/cos.json, 兼容旧路径

    1.2.0 - 2026/05/19
        :brief COS 改为默认下载源, 新增 --prefer-original 跳过 COS

    1.1.0 - 2026/05/19
        :brief 新增 COS 下载源支持, 嵌入式平台自动优先 COS

    1.0.0 - 2026/03/22
        :brief 初始版本
'''
import sys
import argparse
import logging
import json
import time
import platform
import urllib.request
from pathlib import Path

# 设置项目路径
project_root = Path(__file__).resolve().parent.parent
src_root = project_root / "src"
sys.path.insert(0, str(src_root))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger("install_models")

# 模型注册表: name -> (module_path, class_name)
MODEL_REGISTRY = {
    "whisper": ("model.model_whisper", "ModelLoader"),
    "piper": ("model.model_piper", "PiperModelLoader"),
    "yolo": ("model.model_yolo", "ModelLoader"),
    "nanotrack": ("model.model_nanotrack", "ModelLoader"),
}

# COS 文件映射: model_name -> [(cos_key_suffix, local_relative_path)]
COS_MODEL_FILES = {
    "piper": [
        ("piper/zh_CN-huayan-medium.onnx", "model/model_piper/zh_CN-huayan-medium.onnx"),
        ("piper/zh_CN-huayan-medium.onnx.json", "model/model_piper/zh_CN-huayan-medium.onnx.json"),
    ],
    "yolo": [
        ("yolo/yolov5s.pt", "model/model_yolo/yolov5s.pt"),
    ],
    "nanotrack": [
        ("nanotrack/nanotrack_backbone_sim.onnx", "model/model_nanotrack/nanotrack_backbone_sim.onnx"),
        ("nanotrack/nanotrack_head_sim.onnx", "model/model_nanotrack/nanotrack_head_sim.onnx"),
    ],
    "whisper": [
        ("whisper/base.pt", "model/model_whisper/base.pt"),
    ],
}


def is_embedded_platform() -> bool:
    '''检测是否为嵌入式平台 (Linux/ARM)'''
    return platform.system() == 'Linux' and platform.machine().startswith('aarch')


def load_cos_config() -> dict | None:
    '''尝试加载 COS 配置，优先 config/cos.json，兼容 .pri-tools/cos_config.json'''
    # 优先从 config/cos.json 加载 (已提交到仓库)
    config_path = project_root / "config" / "cos.json"
    if not config_path.exists():
        # 兼容旧路径
        config_path = project_root / ".pri-tools" / "cos_config.json"
    if not config_path.exists():
        return None

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        if not config.get("appid"):
            return None
        config["full_bucket"] = f"{config['bucket']}-{config['appid']}"
        return config
    except Exception:
        return None


def get_cos_url(config: dict, cos_key: str) -> str:
    '''构建 COS 公有读 URL'''
    prefix = config.get("model_prefix", "models/")
    return (
        f"https://{config['full_bucket']}.cos.{config['region']}"
        f".myqcloud.com/{prefix}{cos_key}"
    )


def download_from_cos(config: dict, name: str) -> bool:
    '''从 COS 下载模型文件 (公有读, 无需 SDK)'''
    files = COS_MODEL_FILES.get(name, [])
    if not files:
        return False

    all_ok = True
    for cos_suffix, local_rel in files:
        local_path = src_root / local_rel
        if local_path.exists() and local_path.stat().st_size > 0:
            logger.debug(f"COS 跳过 (已存在): {local_rel}")
            continue

        url = get_cos_url(config, cos_suffix)
        local_path.parent.mkdir(parents=True, exist_ok=True)
        logger.info(f"[COS] 下载 {cos_suffix}")

        try:
            urllib.request.urlretrieve(url, str(local_path))
            size_mb = local_path.stat().st_size / (1024 * 1024)
            logger.info(f"  COS 下载完成 ({size_mb:.1f} MB)")
        except Exception as e:
            logger.warning(f"  COS 下载失败: {e}")
            if local_path.exists():
                local_path.unlink()
            all_ok = False

    return all_ok


def load_model_loader(name: str):
    '''动态加载模型加载器实例'''
    module_path, class_name = MODEL_REGISTRY[name]
    try:
        import importlib
        # 阻止 core/__init__.py 的全量导入 (会拉入 HAL → pyaudio)
        # 仅需要 core.init.model 基类，手动注入占位模块
        if 'core' not in sys.modules:
            import types
            core_stub = types.ModuleType('core')
            core_stub.__path__ = [str(src_root / 'core')]
            sys.modules['core'] = core_stub
        if 'core.init' not in sys.modules:
            import types
            init_stub = types.ModuleType('core.init')
            init_stub.__path__ = [str(src_root / 'core' / 'init')]
            sys.modules['core.init'] = init_stub
        # 真正导入 core.init.model (不触发 core/__init__.py)
        if 'core.init.model' not in sys.modules:
            spec = importlib.util.spec_from_file_location(
                'core.init.model', str(src_root / 'core' / 'init' / 'model.py'))
            model_mod = importlib.util.module_from_spec(spec)
            sys.modules['core.init.model'] = model_mod
            spec.loader.exec_module(model_mod)
        
        mod = importlib.import_module(module_path)
        cls = getattr(mod, class_name)
        return cls()
    except Exception as e:
        logger.error(f"无法加载 {name} 模型加载器: {e}")
        return None


def check_status(names: list) -> dict:
    '''检查模型状态'''
    results = {}
    for name in names:
        loader = load_model_loader(name)
        if loader is None:
            results[name] = {"status": "error", "message": "加载器不可用"}
            continue

        try:
            size = loader.default_size
            sizes = loader.get_allSizes()
            _, ok = loader.verify(size=size, load=False)
            results[name] = {
                "status": "installed" if ok else "missing",
                "default_size": size,
                "supported_sizes": sizes,
            }
        except Exception as e:
            results[name] = {"status": "error", "message": str(e)}

    return results


def install_model(name: str, verify: bool = False, prefer_original: bool = False) -> bool:
    '''安装单个模型，默认优先 COS 源'''
    loader = load_model_loader(name)
    if loader is None:
        return False

    size = loader.default_size
    logger.info(f"--- {name} ({size}) ---")

    # 先检查是否已安装
    try:
        _, exists = loader.verify(size=size, load=False)
        if exists:
            logger.info(f"{name}: 已安装，跳过下载")
            if verify:
                logger.info(f"{name}: 正在加载验证...")
                _, ok = loader.verify(size=size, load=True)
                if ok:
                    logger.info(f"{name}: 加载验证通过")
                else:
                    logger.warning(f"{name}: 加载验证失败")
                    return False
            return True
    except Exception:
        pass

    # COS 优先下载 (默认行为, 除非指定 --prefer-original)
    cos_config = load_cos_config()
    if cos_config and not prefer_original:
        logger.info(f"{name}: 尝试从 COS 下载...")
        if download_from_cos(cos_config, name):
            # COS 下载后验证
            try:
                _, ok = loader.verify(size=size, load=False)
                if ok:
                    logger.info(f"{name}: COS 下载成功")
                    if verify:
                        _, ok = loader.verify(size=size, load=True)
                        if not ok:
                            logger.warning(f"{name}: COS 文件加载验证失败")
                            return False
                    return True
            except Exception:
                pass
        logger.info(f"{name}: COS 不可用, 回退到原始源")

    # 原始源下载
    start = time.time()
    try:
        _, success = loader.install(size=size)
    except Exception as e:
        logger.error(f"{name}: 下载失败 — {e}")
        return False

    elapsed = time.time() - start

    if not success:
        logger.error(f"{name}: 下载失败")
        return False

    logger.info(f"{name}: 下载完成 ({elapsed:.1f}s)")

    # 验证
    if verify:
        logger.info(f"{name}: 正在加载验证...")
        try:
            _, ok = loader.verify(size=size, load=True)
            if ok:
                logger.info(f"{name}: 加载验证通过")
            else:
                logger.warning(f"{name}: 加载验证失败")
                return False
        except Exception as e:
            logger.warning(f"{name}: 加载验证异常 — {e}")
            return False

    return True


def main():
    parser = argparse.ArgumentParser(
        description="AC_FS32 模型统一下载工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/install_models.py              # 下载全部模型
  python scripts/install_models.py --only piper yolo  # 仅下载指定模型
  python scripts/install_models.py --verify     # 下载后加载验证
  python scripts/install_models.py --status     # 仅检查安装状态
        """
    )
    parser.add_argument(
        "--only", nargs="+", choices=list(MODEL_REGISTRY.keys()),
        help="仅下载指定模型"
    )
    parser.add_argument(
        "--verify", action="store_true",
        help="下载后通过加载模型进行验证 (较慢)"
    )
    parser.add_argument(
        "--status", action="store_true",
        help="仅检查模型安装状态，不下载"
    )
    parser.add_argument(
        "--prefer-original", action="store_true",
        help="跳过 COS 源, 直接使用原始下载源 (GitHub/HuggingFace)"
    )

    args = parser.parse_args()
    names = args.only or list(MODEL_REGISTRY.keys())

    print(f"\n{'=' * 50}")
    print(f"  AC_FS32 模型管理工具")
    print(f"  目标模型: {', '.join(names)}")
    cos_config = load_cos_config()
    if cos_config:
        print(f"  COS 源: {cos_config['full_bucket']} ({cos_config['region']})")
    if args.prefer_original:
        print(f"  下载优先级: 原始源 (COS 已跳过)")
    elif cos_config:
        print(f"  下载优先级: COS -> 原始源")
    else:
        print(f"  下载优先级: 原始源 (COS 未配置)")
    print(f"{'=' * 50}\n")

    if args.status:
        results = check_status(names)
        for name, info in results.items():
            status = info["status"]
            icon = {"installed": "OK", "missing": "MISS", "error": "ERR"}.get(status, "?")
            print(f"  [{icon}] {name:12s} — {status}")
            if status == "installed":
                print(f"       默认: {info.get('default_size', '?')}, 可选: {info.get('supported_sizes', [])}")
            elif status == "error":
                print(f"       错误: {info.get('message', '?')}")
        print()
        return

    # 下载
    success_count = 0
    fail_count = 0

    for name in names:
        try:
            ok = install_model(name, verify=args.verify, prefer_original=args.prefer_original)
            if ok:
                success_count += 1
            else:
                fail_count += 1
        except KeyboardInterrupt:
            logger.warning("\n用户中断")
            break
        except Exception as e:
            logger.error(f"{name}: 未预期的错误 — {e}")
            fail_count += 1

    # 汇总
    print(f"\n{'=' * 50}")
    print(f"  结果: {success_count} 成功, {fail_count} 失败")
    print(f"{'=' * 50}\n")

    sys.exit(1 if fail_count > 0 else 0)


if __name__ == "__main__":
    main()
