'''
:brief 地图模块 REST 路由
:desc 提供地图 CRUD、建图启停及栅格图片导出端点。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import io
import logging
from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from PIL import Image
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import get_current_user
from backend.database.models import Device, Map, User
from backend.database.session import get_db
from backend.mapping.map_store import delete_map, list_maps, load_map, save_map
from backend.mapping.schemas import MapData, MapInfo
from backend.mapping.slam_processor import slam_processor
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()


# ── 查询 ────────────────────────────────────────────────────


@router.get("/", response_model=ApiResponse)
def api_list_maps(
    device_id: Optional[str] = Query(None, description="按设备 ID 过滤"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 列出地图
    :param device_id: 可选设备 ID 过滤
    :return 地图信息列表
    '''
    maps = list_maps(db, device_id=device_id)
    items = [MapInfo.model_validate(m) for m in maps]
    return ApiResponse(data=[item.model_dump() for item in items])


@router.get("/{map_id}", response_model=ApiResponse)
def api_get_map(
    map_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取地图详情（含 Base64 栅格数据）
    :param map_id: 地图 ID
    :return 地图完整数据
    '''
    map_obj = load_map(db, map_id)
    if map_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图不存在")

    info = MapInfo.model_validate(map_obj)
    grid_b64 = MapData.encode_grid(map_obj.grid_data) if map_obj.grid_data else None
    data = MapData(map_info=info, grid_data=grid_b64)
    return ApiResponse(data=data.model_dump())


@router.get("/{map_id}/image")
def api_get_map_image(
    map_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取地图栅格 PNG 图片
    :param map_id: 地图 ID
    :return PNG 图片流
    '''
    map_obj = load_map(db, map_id)
    if map_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图不存在")
    if not map_obj.grid_data or map_obj.width == 0 or map_obj.height == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图无栅格数据")

    grid = np.frombuffer(map_obj.grid_data, dtype=np.float32).reshape(
        map_obj.height, map_obj.width,
    )
    img = _grid_to_image(grid)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


# ── 建图控制 ────────────────────────────────────────────────


@router.post("/{device_id}/start", response_model=ApiResponse)
def api_start_mapping(
    device_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 启动建图
    :param device_id: 设备 ID
    :return 操作结果
    '''
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="设备不存在")

    # 重置内存中旧地图
    slam_processor.reset_map(device_id)

    # 通过 MQTT 通知设备开始建图
    _publish_mqtt(device_id, {"command": "start_mapping"})

    logger.info("[Mapping] device=%s 建图已启动", device_id)
    return ApiResponse(message="建图已启动")


@router.post("/{device_id}/stop", response_model=ApiResponse)
def api_stop_mapping(
    device_id: str,
    name: str = Query("default", description="保存的地图名称"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 停止建图并保存当前地图
    :param device_id: 设备 ID
    :param name: 地图名称
    :return 保存后的地图信息
    '''
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="设备不存在")

    grid = slam_processor.get_current_map(device_id)
    if grid is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前无建图数据")

    # 保存到数据库（使用 device 内部主键作为外键）
    h, w = grid.shape
    map_obj = save_map(
        db,
        device_id=device.id,
        name=name,
        grid=grid,
        resolution=slam_processor._resolution,
        width=w,
        height=h,
    )

    # 通过 MQTT 通知设备停止建图
    _publish_mqtt(device_id, {"command": "stop_mapping"})

    logger.info("[Mapping] device=%s 建图已停止，地图 id=%s", device_id, map_obj.id)
    info = MapInfo.model_validate(map_obj)
    return ApiResponse(message="建图已停止并保存", data=info.model_dump())


# ── 删除 ────────────────────────────────────────────────────


@router.delete("/{map_id}", response_model=ApiResponse)
def api_delete_map(
    map_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 删除地图
    :param map_id: 地图 ID
    :return 操作结果
    '''
    if not delete_map(db, map_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图不存在")
    return ApiResponse(message="地图已删除")


# ── 辅助 ────────────────────────────────────────────────────


def _grid_to_image(grid: np.ndarray) -> Image.Image:
    '''
    :brief 将对数几率栅格转换为灰度图
    :param grid: float32 栅格数组
    :return PIL 灰度图像（0=黑/占据, 128=未知, 255=白/空闲）
    '''
    # 将 log-odds 映射到 [0, 255]：负值(free)→白, 正值(occ)→黑, 0→灰
    normalized = 1.0 / (1.0 + np.exp(-grid))           # sigmoid → [0,1]
    pixels = ((1.0 - normalized) * 255).astype(np.uint8)  # 反转：occupied=黑
    return Image.fromarray(pixels, mode="L")


def _publish_mqtt(device_id: str, payload: dict) -> None:
    '''
    :brief 通过 MQTT 桥接发送命令（安全失败）
    :param device_id: 设备 ID
    :param payload: 消息载荷
    '''
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        topic = f"ac_fs32/{device_id}/command"
        mqtt_bridge.publish(topic, payload)
    except Exception as e:
        logger.warning("[Mapping] MQTT 发送失败: %s", e)
