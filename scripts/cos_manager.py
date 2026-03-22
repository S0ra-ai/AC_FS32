#!/usr/bin/env python3
'''
:brief COS 对象存储管理工具
:desc
    管理腾讯云 COS 上的模型文件。支持:
      - 创建存储桶 (--init)
      - 上传本地模型到 COS (--upload)
      - 查询 COS 上的模型状态 (--status)
      - 从 COS 下载模型 (--download)

    凭证配置 (二选一):
      方式A: .pri-tools/SecretKey.csv  — SecretId, SecretKey (项目所有者, 仅上传需要)
      方式B: --secret-id / --secret-key 命令行参数 (协作者)

    COS 源配置:
      config/cos.json — 桶名/区域/APPID (已提交到仓库, 所有协作者共用)

    使用方法:
      python scripts/cos_manager.py --init             # 创建桶
      python scripts/cos_manager.py --upload           # 上传全部模型
      python scripts/cos_manager.py --upload --only piper yolo
      python scripts/cos_manager.py --status           # 查询COS状态
      python scripts/cos_manager.py --download         # 从COS下载全部
      python scripts/cos_manager.py --download --only whisper

:author AI
:date 2026/03/22
:version 1.4.0
:history
    1.4.0 - 2026/03/22
        :brief COS 配置迁移至 config/cos.json (提交到仓库, 协作者共用)

    1.3.0 - 2026/05/19
        :brief 上传前检测远端文件, 大小一致则跳过避免重复上传

    1.2.0 - 2026/05/19
        :brief APPID 为空时自动从 COS API 检测并回写

    1.1.0 - 2026/05/19
        :brief 支持 --secret-id / --secret-key CLI 参数传入凭证

    1.0.0 - 2026/05/19
        :brief 初始版本 — COS 桶管理/上传/下载/状态查询
'''
import sys
import csv
import json
import argparse
import logging
import os
import time
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
src_root = project_root / "src"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger("cos_manager")

# 模型文件映射: model_name -> [(cos_key_suffix, local_relative_path)]
MODEL_FILES = {
    "piper": [
        ("piper/zh_CN-huayan-medium.onnx", "model/model_piper/zh_CN-huayan-medium.onnx"),
        ("piper/zh_CN-huayan-medium.onnx.json", "model/model_piper/zh_CN-huayan-medium.onnx.json"),
    ],
    "yolo": [
        ("yolo/yolov8s.pt", "model/model_yolo/yolov8s.pt"),
    ],
    "nanotrack": [
        ("nanotrack/nanotrack_backbone_sim.onnx", "model/model_nanotrack/nanotrack_backbone_sim.onnx"),
        ("nanotrack/nanotrack_head_sim.onnx", "model/model_nanotrack/nanotrack_head_sim.onnx"),
    ],
    "whisper": [
        ("whisper/base.pt", "model/model_whisper/base.pt"),
    ],
}


def load_cos_config(secret_id: str = None, secret_key: str = None) -> dict:
    '''
    :brief 加载 COS 配置和凭证
    :param secret_id: 命令行传入的 SecretId (优先于文件)
    :param secret_key: 命令行传入的 SecretKey (优先于文件)
    '''
    pri_dir = project_root / ".pri-tools"

    # COS 配置: 优先 config/cos.json (已提交到仓库), 兼容 .pri-tools/cos_config.json
    config_path = project_root / "config" / "cos.json"
    if not config_path.exists():
        config_path = pri_dir / "cos_config.json"
    if not config_path.exists():
        logger.error(f"COS 配置文件不存在: config/cos.json")
        logger.error("请确认项目仓库已包含 config/cos.json")
        sys.exit(1)

    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    # 先加载凭证 (APPID 自动检测需要凭证)
    # CLI 参数优先，否则从 SecretKey.csv 读取
    if secret_id and secret_key:
        config["secret_id"] = secret_id
        config["secret_key"] = secret_key
    else:
        csv_path = pri_dir / "SecretKey.csv"
        if not csv_path.exists():
            logger.error(f"凭证文件不存在: {csv_path}")
            logger.error("请通过 --secret-id 和 --secret-key 参数传入凭证")
            sys.exit(1)

        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            row = next(reader)
            config["secret_id"] = row["SecretId"]
            config["secret_key"] = row["SecretKey"]

    # APPID 为空时自动从 COS API 检测 (从已有桶名后缀提取)
    if not config.get("appid"):
        logger.info("appid 为空, 尝试从 COS API 自动检测...")
        try:
            from qcloud_cos import CosConfig, CosS3Client
            tmp_cfg = CosConfig(
                Region=config.get("region", "ap-guangzhou"),
                SecretId=config["secret_id"],
                SecretKey=config["secret_key"],
            )
            tmp_client = CosS3Client(tmp_cfg)
            resp = tmp_client.list_buckets()
            # 从桶列表提取 APPID (桶名格式: {name}-{appid})
            appid = None
            bucket_prefix = config.get("bucket", "ac-fs32-resource")
            buckets = resp.get("Buckets", {}).get("Bucket", [])
            if isinstance(buckets, dict):
                buckets = [buckets]
            # 优先匹配本项目桶
            for b in buckets:
                bname = b.get("Name", "")
                if bname.startswith(bucket_prefix + "-"):
                    appid = bname[len(bucket_prefix) + 1:]
                    break
            # 回退: 从任意桶名提取数字后缀
            if not appid:
                for b in buckets:
                    bname = b.get("Name", "")
                    idx = bname.rfind("-")
                    if idx > 0 and bname[idx + 1:].isdigit():
                        appid = bname[idx + 1:]
                        break
            if appid:
                config["appid"] = appid
                with open(config_path, 'r', encoding='utf-8') as f:
                    raw = json.load(f)
                raw["appid"] = appid
                with open(config_path, 'w', encoding='utf-8') as f:
                    json.dump(raw, f, ensure_ascii=False, indent=4)
                logger.info(f"自动检测到 APPID: {appid}, 已写入 cos_config.json")
            else:
                logger.error("账号下无存储桶, 无法自动检测 APPID")
                logger.error("请手动填写 cos_config.json 中的 appid 字段")
                sys.exit(1)
        except Exception as e:
            logger.error(f"自动检测 APPID 失败: {e}")
            logger.error("请手动填写 cos_config.json 中的 appid 字段")
            sys.exit(1)

    config["full_bucket"] = f"{config['bucket']}-{config['appid']}"
    return config


def get_cos_client(config: dict):
    '''创建 COS 客户端实例'''
    try:
        from qcloud_cos import CosConfig, CosS3Client
    except ImportError:
        logger.error("未安装 cos-python-sdk-v5，请执行:")
        logger.error("  pip install cos-python-sdk-v5")
        sys.exit(1)

    cos_config = CosConfig(
        Region=config["region"],
        SecretId=config["secret_id"],
        SecretKey=config["secret_key"],
    )
    return CosS3Client(cos_config)


def get_public_url(config: dict, cos_key: str) -> str:
    '''构建公有读 URL'''
    return (
        f"https://{config['full_bucket']}.cos.{config['region']}"
        f".myqcloud.com/{cos_key}"
    )


def cmd_init(config: dict):
    '''创建 COS 存储桶 (如果不存在)'''
    client = get_cos_client(config)
    bucket = config["full_bucket"]

    # 先检查桶是否已存在
    try:
        client.head_bucket(Bucket=bucket)
        logger.info(f"存储桶已存在: {bucket}")
        return
    except Exception:
        pass  # 桶不存在, 尝试创建

    logger.info(f"正在创建存储桶: {bucket} ({config['region']})")

    try:
        client.create_bucket(
            Bucket=bucket,
            ACL='public-read',
        )
        logger.info(f"存储桶创建成功: {bucket}")
    except Exception as e:
        err_msg = str(e)
        if 'BucketAlreadyOwnedByYou' in err_msg or 'BucketAlreadyExists' in err_msg:
            logger.info(f"存储桶已存在: {bucket}")
        elif 'AccessDenied' in err_msg:
            logger.error(f"无权创建存储桶, 请在腾讯云控制台手动创建: {bucket}")
            logger.error("桶配置: 区域={}, ACL=public-read".format(config['region']))
            sys.exit(1)
        else:
            logger.error(f"创建存储桶失败: {e}")
            sys.exit(1)


def cmd_upload(config: dict, names: list):
    '''上传模型文件到 COS (自动跳过已存在且大小一致的文件)'''
    client = get_cos_client(config)
    bucket = config["full_bucket"]
    prefix = config.get("model_prefix", "models/")

    success, skipped, failed = 0, 0, 0

    for name in names:
        files = MODEL_FILES.get(name, [])
        for cos_suffix, local_rel in files:
            local_path = src_root / local_rel
            cos_key = f"{prefix}{cos_suffix}"

            if not local_path.exists():
                logger.warning(f"[跳过] {name}: 本地文件不存在 — {local_path}")
                failed += 1
                continue

            file_size = local_path.stat().st_size
            size_mb = file_size / (1024 * 1024)

            # 检查远端是否已存在且大小一致
            try:
                resp = client.head_object(Bucket=bucket, Key=cos_key)
                remote_size = int(resp.get("Content-Length", -1))
                if remote_size == file_size:
                    logger.info(f"[跳过] {cos_key} ({size_mb:.1f} MB) — 远端已存在且大小一致")
                    skipped += 1
                    continue
                else:
                    logger.info(f"[覆盖] {cos_key} (本地 {file_size}B vs 远端 {remote_size}B)")
            except Exception:
                pass  # 远端不存在, 正常上传

            logger.info(f"[上传] {cos_key} ({size_mb:.1f} MB)")

            start = time.time()
            try:
                client.upload_file(
                    Bucket=bucket,
                    Key=cos_key,
                    LocalFilePath=str(local_path),
                    EnableMD5=True,
                )
                elapsed = time.time() - start
                speed = size_mb / elapsed if elapsed > 0 else 0
                logger.info(f"  完成 ({elapsed:.1f}s, {speed:.1f} MB/s)")
                success += 1
            except Exception as e:
                logger.error(f"  上传失败: {e}")
                failed += 1

    print(f"\n上传结果: {success} 上传, {skipped} 跳过, {failed} 失败")
    return failed == 0


def cmd_status(config: dict, names: list):
    '''查询 COS 上的模型状态'''
    client = get_cos_client(config)
    bucket = config["full_bucket"]
    prefix = config.get("model_prefix", "models/")

    for name in names:
        files = MODEL_FILES.get(name, [])
        print(f"\n  [{name}]")
        for cos_suffix, local_rel in files:
            cos_key = f"{prefix}{cos_suffix}"
            try:
                resp = client.head_object(Bucket=bucket, Key=cos_key)
                size = int(resp.get('Content-Length', 0))
                size_mb = size / (1024 * 1024)
                last_mod = resp.get('Last-Modified', '?')
                url = get_public_url(config, cos_key)
                print(f"    [OK] {cos_suffix:45s} {size_mb:8.1f} MB  {last_mod}")
                print(f"         URL: {url}")
            except Exception:
                print(f"    [--] {cos_suffix:45s} 不存在")


def cmd_download(config: dict, names: list):
    '''从 COS 公有读 URL 下载模型'''
    import urllib.request

    prefix = config.get("model_prefix", "models/")
    success, failed = 0, 0

    for name in names:
        files = MODEL_FILES.get(name, [])
        for cos_suffix, local_rel in files:
            local_path = src_root / local_rel
            cos_key = f"{prefix}{cos_suffix}"
            url = get_public_url(config, cos_key)

            if local_path.exists() and local_path.stat().st_size > 0:
                logger.info(f"[跳过] {name}/{cos_suffix}: 本地已存在")
                success += 1
                continue

            local_path.parent.mkdir(parents=True, exist_ok=True)
            logger.info(f"[下载] {url}")

            start = time.time()
            try:
                urllib.request.urlretrieve(url, str(local_path))
                elapsed = time.time() - start
                size_mb = local_path.stat().st_size / (1024 * 1024)
                speed = size_mb / elapsed if elapsed > 0 else 0
                logger.info(f"  完成 ({elapsed:.1f}s, {speed:.1f} MB/s, {size_mb:.1f} MB)")
                success += 1
            except Exception as e:
                logger.error(f"  下载失败: {e}")
                if local_path.exists():
                    local_path.unlink()
                failed += 1

    print(f"\n下载结果: {success} 成功, {failed} 失败")
    return failed == 0


def main():
    parser = argparse.ArgumentParser(
        description="AC_FS32 COS 对象存储管理工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/cos_manager.py --init                    # 创建存储桶
  python scripts/cos_manager.py --upload                  # 上传全部模型
  python scripts/cos_manager.py --upload --only piper     # 仅上传 Piper
  python scripts/cos_manager.py --status                  # COS 状态查询
  python scripts/cos_manager.py --download                # 从 COS 下载
  python scripts/cos_manager.py --download --only whisper # 仅下载 Whisper

配置文件:
  config/cos.json              — COS 公共配置 (桶名/区域, 已提交到仓库)
  .pri-tools/SecretKey.csv     — 腾讯云 SecretId/SecretKey (仅项目所有者)
        """
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--init", action="store_true", help="创建 COS 存储桶")
    group.add_argument("--upload", action="store_true", help="上传模型到 COS")
    group.add_argument("--status", action="store_true", help="查询 COS 模型状态")
    group.add_argument("--download", action="store_true", help="从 COS 下载模型")

    parser.add_argument(
        "--only", nargs="+", choices=list(MODEL_FILES.keys()),
        help="仅操作指定模型"
    )
    parser.add_argument(
        "--secret-id", type=str, default=None,
        help="腾讯云 SecretId (未配置 .pri-tools/SecretKey.csv 时使用)"
    )
    parser.add_argument(
        "--secret-key", type=str, default=None,
        help="腾讯云 SecretKey (未配置 .pri-tools/SecretKey.csv 时使用)"
    )

    args = parser.parse_args()
    names = args.only or list(MODEL_FILES.keys())

    # 校验 --secret-id 和 --secret-key 需成对使用
    if bool(args.secret_id) != bool(args.secret_key):
        parser.error("--secret-id 和 --secret-key 必须同时提供")

    config = load_cos_config(secret_id=args.secret_id, secret_key=args.secret_key)

    print(f"\n{'=' * 55}")
    print(f"  AC_FS32 COS 管理工具")
    print(f"  桶: {config['full_bucket']} ({config['region']})")
    print(f"  目标: {', '.join(names)}")
    print(f"{'=' * 55}\n")

    if args.init:
        cmd_init(config)
    elif args.upload:
        ok = cmd_upload(config, names)
        sys.exit(0 if ok else 1)
    elif args.status:
        cmd_status(config, names)
    elif args.download:
        ok = cmd_download(config, names)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
