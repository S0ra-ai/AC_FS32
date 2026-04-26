'''
:brief 轻量 SLAM 处理模块
:desc
    为 compute worker 提供离线栅格地图生成。
    复用 src/sub/slam/occupancy_grid.py 的 OccupancyGrid 类，
    从建图会话帧数据生成占据栅格地图。

:author AC_FS32
:date 2026/03/24
:version 1.0.0
:history
    1.0.0 - 2026/03/24
        :brief 初始创建
'''

import json
import logging
import math
import os
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# ── OccupancyGrid 内联导入 ──────────────────────────────────
# compute worker 容器中 src/sub/slam/ 被 COPY 到 /app/src/sub/slam/
# 通过 sys.path 注入兼容 import
import sys
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))
if str(_project_root / "src") not in sys.path:
    sys.path.insert(0, str(_project_root / "src"))

from src.sub.slam.occupancy_grid import OccupancyGrid


# ── 默认参数 ─────────────────────────────────────────────────
DEFAULT_GRID_WIDTH = 400
DEFAULT_GRID_HEIGHT = 400
DEFAULT_RESOLUTION = 0.05  # 米/格
DEFAULT_ORIGIN_X = -10.0
DEFAULT_ORIGIN_Y = -10.0


def _generate_simulated_scans(
    num_frames: int = 100,
    scan_points_per_frame: int = 360,
    max_range: float = 8.0,
) -> List[Dict[str, Any]]:
    '''
    :brief 生成模拟激光扫描帧
    :desc 模拟机器人沿方形路径行走并采集扫描数据，用于无真实帧数据时的测试。
    :param num_frames: 帧数
    :param scan_points_per_frame: 每帧扫描点数
    :param max_range: 最大量程 (m)
    :return 帧列表，每项为 {"pose": {...}, "scan_points": [...]}
    '''
    frames = []
    # 方形路径参数
    path_length = 6.0  # 边长 (m)
    speed = 0.3         # m/frame

    for i in range(num_frames):
        t = i * speed
        cycle = 4 * path_length
        t_mod = t % cycle

        if t_mod < path_length:
            x = t_mod
            y = 0.0
            yaw = 0.0
        elif t_mod < 2 * path_length:
            x = path_length
            y = t_mod - path_length
            yaw = math.pi / 2
        elif t_mod < 3 * path_length:
            x = path_length - (t_mod - 2 * path_length)
            y = path_length
            yaw = math.pi
        else:
            x = 0.0
            y = path_length - (t_mod - 3 * path_length)
            yaw = 3 * math.pi / 2

        scan_points = []
        for j in range(scan_points_per_frame):
            angle = -math.pi + 2 * math.pi * j / scan_points_per_frame
            # 模拟墙面距离：离中心越近越近
            base_dist = max_range * 0.6
            noise = random.gauss(0, 0.05)
            dist = max(0.1, min(max_range, base_dist + noise))
            scan_points.append((angle, dist))

        frames.append({
            "pose": {"x": x, "y": y, "theta": yaw},
            "scan_points": scan_points,
        })

    return frames


def _load_frames_from_dir(frames_dir: str) -> List[Dict[str, Any]]:
    '''
    :brief 从目录加载帧数据
    :desc 读取 frames_dir 下的 .json 帧文件，每个文件包含 pose 和 scan_points。
          如果目录不存在或为空，返回空列表。
    :param frames_dir: 帧数据目录
    :return 帧列表
    '''
    frames = []
    frames_path = Path(frames_dir)
    if not frames_path.is_dir():
        logger.warning("[ComputeSLAM] 帧目录不存在: %s", frames_dir)
        return frames

    json_files = sorted(frames_path.glob("*.json"))
    for jf in json_files:
        try:
            with open(jf, "r", encoding="utf-8") as f:
                frame = json.load(f)
            # 兼容两种格式：直接 scan_points 或 ranges/angle_min/angle_increment
            if "scan_points" in frame:
                frames.append(frame)
            elif "ranges" in frame:
                # 转换为 (angle, distance) 格式
                ranges = frame["ranges"]
                angle_min = frame.get("angle_min", -math.pi)
                angle_inc = frame.get("angle_increment", 2 * math.pi / max(len(ranges), 1))
                pose = frame.get("pose", {"x": 0.0, "y": 0.0, "theta": 0.0})
                scan_points = []
                for k, r in enumerate(ranges):
                    if r > 0:
                        scan_points.append((angle_min + k * angle_inc, r))
                frames.append({"pose": pose, "scan_points": scan_points})
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning("[ComputeSLAM] 跳过无效帧文件 %s: %s", jf.name, e)

    logger.info("[ComputeSLAM] 从 %s 加载了 %d 帧", frames_dir, len(frames))
    return frames


def process_mapping_session(
    session_id: str,
    frames_dir: Optional[str] = None,
    grid_width: int = DEFAULT_GRID_WIDTH,
    grid_height: int = DEFAULT_GRID_HEIGHT,
    resolution: float = DEFAULT_RESOLUTION,
    origin_x: float = DEFAULT_ORIGIN_X,
    origin_y: float = DEFAULT_ORIGIN_Y,
    output_dir: Optional[str] = None,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    '''
    :brief 处理建图会话，生成占据栅格地图
    :desc
        1. 从 frames_dir 加载帧数据（若无则生成模拟数据）
        2. 用 OccupancyGrid 逐帧更新
        3. 保存 grid.npy 和 metadata.json
    :param session_id: 建图会话 ID
    :param frames_dir: 帧数据目录路径，可选
    :param grid_width: 栅格宽度
    :param grid_height: 栅格高度
    :param resolution: 分辨率（米/格）
    :param origin_x: 栅格原点 X
    :param origin_y: 栅格原点 Y
    :param output_dir: 输出目录，默认 data/compute/{session_id}
    :return (grid_data, metadata) 元组
    '''
    if output_dir is None:
        output_dir = str(_project_root / "data" / "compute" / session_id)
    os.makedirs(output_dir, exist_ok=True)

    logger.info("[ComputeSLAM] 开始处理会话 %s, 栅格=%dx%d, 分辨率=%.3f",
                session_id, grid_width, grid_height, resolution)

    # 加载或生成帧
    frames = []
    if frames_dir:
        frames = _load_frames_from_dir(frames_dir)
    if not frames:
        logger.info("[ComputeSLAM] 无真实帧数据，使用模拟数据")
        frames = _generate_simulated_scans(num_frames=80)

    # 初始化 OccupancyGrid
    grid = OccupancyGrid(
        width=grid_width,
        height=grid_height,
        resolution=resolution,
        origin_x=origin_x,
        origin_y=origin_y,
    )

    # 逐帧更新
    total_updated = 0
    for i, frame in enumerate(frames):
        pose = frame.get("pose", {})
        scan_points = frame.get("scan_points", [])
        count = grid.update_from_scan(
            robot_x=pose.get("x", 0.0),
            robot_y=pose.get("y", 0.0),
            robot_yaw=pose.get("theta", 0.0),
            scan_points=scan_points,
        )
        total_updated += count

        if (i + 1) % 20 == 0:
            logger.info("[ComputeSLAM] 已处理 %d/%d 帧, 累计更新 %d 栅格",
                        i + 1, len(frames), total_updated)

    # 保存栅格数据
    grid_data = grid.get_grid()
    npy_path = os.path.join(output_dir, "grid.npy")
    np.save(npy_path, grid_data)

    # 构建并保存元数据
    metadata = {
        "session_id": session_id,
        "grid_width": grid_width,
        "grid_height": grid_height,
        "resolution": resolution,
        "origin": [origin_x, origin_y],
        "frames_processed": len(frames),
        "total_cells_updated": total_updated,
        "grid_data_shape": list(grid_data.shape),
        "grid_data_dtype": str(grid_data.dtype),
    }
    meta_path = os.path.join(output_dir, "metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    logger.info("[ComputeSLAM] 会话 %s 处理完成: %d帧, %d栅格更新, 输出=%s",
                session_id, len(frames), total_updated, output_dir)

    return grid_data, metadata
