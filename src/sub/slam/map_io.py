"""
:brief 地图持久化工具
:desc
    提供占据栅格地图的保存和加载功能。
    栅格数据存储为 numpy .npy 文件，元数据存储为 JSON 文件。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Tuple

import numpy as np

from .occupancy_grid import OccupancyGrid


def save_map(grid: OccupancyGrid, metadata: Dict[str, Any], filepath: str) -> None:
    """
    :brief 保存占据栅格地图
    :desc
        将栅格数据保存为 <filepath>.npy，元数据保存为 <filepath>.json。
        自动创建目标目录。
    :param grid: OccupancyGrid 实例
    :param metadata: 附加元数据字典
    :param filepath: 文件路径（不含后缀）
    """
    dir_path = os.path.dirname(filepath)
    if dir_path:
        os.makedirs(dir_path, exist_ok=True)

    # 保存栅格数据
    np.save(filepath + ".npy", grid.get_grid())

    # 构建完整元数据
    full_meta = {
        "width": grid.width,
        "height": grid.height,
        "resolution": grid.resolution,
        "origin": list(grid.origin),
    }
    full_meta.update(metadata)

    # 保存元数据
    with open(filepath + ".json", "w", encoding="utf-8") as f:
        json.dump(full_meta, f, indent=2, ensure_ascii=False)


def load_map(filepath: str) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    :brief 加载占据栅格地图
    :desc
        从 <filepath>.npy 读取栅格数据，从 <filepath>.json 读取元数据。
    :param filepath: 文件路径（不含后缀）
    :return: (grid_data, metadata) 元组
    :raises FileNotFoundError: 文件不存在时抛出
    """
    npy_path = filepath + ".npy"
    json_path = filepath + ".json"

    if not os.path.exists(npy_path):
        raise FileNotFoundError(f"栅格数据文件不存在: {npy_path}")
    if not os.path.exists(json_path):
        raise FileNotFoundError(f"元数据文件不存在: {json_path}")

    grid_data = np.load(npy_path)

    with open(json_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    return grid_data, metadata
