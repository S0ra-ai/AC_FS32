'''
:brief 地图持久化存储
:desc 提供地图的增删查操作，操作 ORM Map 模型。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
from typing import List, Optional

import numpy as np
from sqlalchemy.orm import Session

from backend.database.models import Map

logger = logging.getLogger(__name__)


def save_map(
    db: Session,
    device_id: str,
    name: str,
    grid: np.ndarray,
    resolution: float,
    width: int,
    height: int,
) -> Map:
    '''
    :brief 保存栅格地图到数据库
    :param db: 数据库会话
    :param device_id: 设备 ID（外键引用 devices.id）
    :param name: 地图名称
    :param grid: numpy 栅格数组
    :param resolution: 米/像素
    :param width: 栅格宽度
    :param height: 栅格高度
    :return 已持久化的 Map 对象
    '''
    grid_bytes = grid.astype(np.float32).tobytes()
    map_obj = Map(
        device_id=device_id,
        name=name,
        resolution=resolution,
        width=width,
        height=height,
        grid_data=grid_bytes,
    )
    db.add(map_obj)
    db.commit()
    db.refresh(map_obj)
    logger.info("[MapStore] 已保存地图 id=%s device=%s name=%s", map_obj.id, device_id, name)
    return map_obj


def load_map(db: Session, map_id: str) -> Optional[Map]:
    '''
    :brief 按 ID 加载地图
    :param db: 数据库会话
    :param map_id: 地图主键
    :return Map 对象或 None
    '''
    return db.query(Map).filter(Map.id == map_id).first()


def list_maps(db: Session, device_id: Optional[str] = None) -> List[Map]:
    '''
    :brief 列出地图（可按设备过滤）
    :param db: 数据库会话
    :param device_id: 可选设备 ID 过滤
    :return Map 对象列表
    '''
    query = db.query(Map)
    if device_id is not None:
        query = query.filter(Map.device_id == device_id)
    return query.order_by(Map.created_at.desc()).all()


def delete_map(db: Session, map_id: str) -> bool:
    '''
    :brief 删除地图
    :param db: 数据库会话
    :param map_id: 地图主键
    :return 是否成功删除
    '''
    map_obj = db.query(Map).filter(Map.id == map_id).first()
    if map_obj is None:
        return False
    db.delete(map_obj)
    db.commit()
    logger.info("[MapStore] 已删除地图 id=%s", map_id)
    return True
