'''
:brief 地图产物生成与上传模块
:desc
    为 compute worker 提供 artifact bundle 生成（PNG 可视化 + JSON 元数据 + SHA256 校验）
    以及向 backend REST API 上传产物报告的功能。

:author AC_FS32
:date 2026/03/24
:version 1.0.0
:history
    1.0.0 - 2026/03/24
        :brief 初始创建
'''

import hashlib
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np

logger = logging.getLogger(__name__)


def compute_sha256(filepath: str) -> str:
    '''
    :brief 计算文件的 SHA256 校验和
    :param filepath: 文件路径
    :return sha256 hex 字符串
    '''
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def create_artifact_bundle(
    grid_data: np.ndarray,
    metadata: Dict[str, Any],
    output_dir: str,
) -> Dict[str, Any]:
    '''
    :brief 从栅格数据和元数据创建 artifact bundle
    :desc
        生成三个文件:
        1. map.png — 三态占据栅格可视化（白=空闲, 黑=占据, 灰=未知）
        2. metadata.json — 完整元数据（含 quality 指标）
        3. checksum.sha256 — bundle 内容的 SHA256 校验
    :param grid_data: OccupancyGrid log-odds 栅格 (float64 ndarray)
    :param metadata: 处理元数据字典
    :param output_dir: 输出目录
    :return bundle 信息字典，含文件路径和 checksum
    '''
    os.makedirs(output_dir, exist_ok=True)

    # ── 生成 PNG 可视化 ──────────────────────────────────────
    png_path = os.path.join(output_dir, "map.png")
    _render_grid_png(grid_data, png_path)

    # ── 构建完整元数据 ──────────────────────────────────────
    # 计算质量指标
    prob = 1.0 - 1.0 / (1.0 + np.exp(grid_data.astype(np.float64)))
    known_mask = (prob > 0.3) | (prob < 0.7)
    coverage = float(np.sum(known_mask) / known_mask.size) if known_mask.size > 0 else 0.0
    occupied_ratio = float(np.sum(prob > 0.7) / max(np.sum(known_mask), 1))

    quality = {
        "coverage": round(coverage, 4),
        "occupied_ratio": round(occupied_ratio, 4),
        "total_cells": int(grid_data.size),
        "known_cells": int(np.sum(known_mask)),
    }

    bundle_meta = {
        **metadata,
        "quality": quality,
        "generated_at": time.time(),
        "files": {
            "grid_png": "map.png",
            "grid_npy": "grid.npy",
            "metadata": "metadata.json",
        },
    }

    meta_path = os.path.join(output_dir, "metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(bundle_meta, f, indent=2, ensure_ascii=False)

    # ── 复制 grid.npy（如果源目录不同） ─────────────────────
    src_npy = os.path.join(
        str(Path(__file__).resolve().parent.parent / "data" / "compute"),
        metadata.get("session_id", ""),
        "grid.npy",
    )
    dst_npy = os.path.join(output_dir, "grid.npy")
    if os.path.isfile(src_npy) and src_npy != dst_npy:
        import shutil
        shutil.copy2(src_npy, dst_npy)
    elif not os.path.isfile(dst_npy):
        # 直接保存当前 grid_data
        np.save(dst_npy, grid_data)

    # ── 生成 checksum ──────────────────────────────────────
    # 对 PNG + metadata.json + grid.npy 计算联合校验和
    hasher = hashlib.sha256()
    for f in sorted(["map.png", "metadata.json", "grid.npy"]):
        fp = os.path.join(output_dir, f)
        if os.path.isfile(fp):
            with open(fp, "rb") as fh:
                for chunk in iter(lambda: fh.read(8192), b""):
                    hasher.update(chunk)

    checksum = f"sha256:{hasher.hexdigest()}"
    checksum_path = os.path.join(output_dir, "checksum.sha256")
    with open(checksum_path, "w") as f:
        f.write(checksum)

    logger.info("[Artifact] bundle 已生成: %s, checksum=%s", output_dir, checksum[:24])

    return {
        "output_dir": output_dir,
        "png_path": png_path,
        "meta_path": meta_path,
        "checksum": checksum,
        "quality": quality,
    }


def _render_grid_png(grid_data: np.ndarray, output_path: str) -> None:
    '''
    :brief 将 log-odds 栅格渲染为 PNG 图片
    :desc
        使用 Pillow 生成灰度 PNG:
        - 白色 (255) = 空闲 (log-odds << 0)
        - 黑色 (0)   = 占据 (log-odds >> 0)
        - 灰色 (128) = 未知 (log-odds ≈ 0)
    :param grid_data: float64 log-odds 栅格
    :param output_path: PNG 输出路径
    '''
    try:
        from PIL import Image
    except ImportError:
        logger.warning("[Artifact] Pillow 未安装，跳过 PNG 生成")
        return

    # log-odds → 概率
    prob = 1.0 - 1.0 / (1.0 + np.exp(grid_data.astype(np.float64)))

    # 概率 → 灰度：p<0.3 → 255(白/空闲), p>0.7 → 0(黑/占据), else → 128(灰/未知)
    gray = np.full(prob.shape, 128, dtype=np.uint8)
    gray[prob < 0.3] = 255   # 空闲
    gray[prob > 0.7] = 0     # 占据

    img = Image.fromarray(gray)
    # 翻转使原点在左下角
    img = img.transpose(Image.FLIP_TOP_BOTTOM)
    img.save(output_path, "PNG")
    logger.debug("[Artifact] PNG 已保存: %s (%dx%d)", output_path, img.width, img.height)


def upload_artifact(
    job_id: str,
    session_id: str,
    bundle: Dict[str, Any],
    backend_url: str,
    token: str,
    map_version: Optional[str] = None,
) -> Dict[str, Any]:
    '''
    :brief 向 backend 上报 artifact
    :desc
        1. POST /api/maps/compute/jobs/{job_id}/progress (status=uploading_artifact)
        2. POST /api/maps/compute/jobs/{job_id}/artifacts (上报产物)
        3. POST /api/maps/compute/jobs/{job_id}/progress (status=succeeded)
    :param job_id: 算力任务 ID
    :param session_id: 建图会话 ID
    :param bundle: create_artifact_bundle 返回的字典
    :param backend_url: backend 基础 URL
    :param token: JWT 认证 token
    :param map_version: 地图版本标识，默认自动生成
    :return API 响应字典
    '''
    import requests

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    base = backend_url.rstrip("/")

    if map_version is None:
        map_version = f"map-{session_id[:8]}-{int(time.time())}"

    # Step 1: 上传中
    resp1 = requests.post(
        f"{base}/api/maps/compute/jobs/{job_id}/progress",
        headers=headers,
        json={"status": "uploading_artifact", "progress": 0.9, "message": "上传产物中"},
        timeout=10,
    )
    resp1.raise_for_status()
    logger.info("[Artifact] 进度上报(uploading): %s", resp1.status_code)

    # Step 2: 上报产物
    artifact_report = {
        "artifact_uri": f"file://{bundle['output_dir']}",
        "checksum": bundle["checksum"],
        "map_version": map_version,
        "quality": bundle.get("quality", {}),
        "metadata": {
            "source": "compute_worker",
            "session_id": session_id,
            "generated_at": bundle.get("quality", {}).get("coverage", 0),
        },
    }
    resp2 = requests.post(
        f"{base}/api/maps/compute/jobs/{job_id}/artifacts",
        headers=headers,
        json=artifact_report,
        timeout=10,
    )
    resp2.raise_for_status()
    logger.info("[Artifact] 产物上报完成: %s", resp2.json().get("message", ""))

    # Step 3: 成功
    resp3 = requests.post(
        f"{base}/api/maps/compute/jobs/{job_id}/progress",
        headers=headers,
        json={"status": "succeeded", "progress": 1.0, "message": "建图完成"},
        timeout=10,
    )
    resp3.raise_for_status()
    logger.info("[Artifact] 进度上报(succeeded): %s", resp3.status_code)

    return resp2.json()
