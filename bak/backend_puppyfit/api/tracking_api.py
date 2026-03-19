"""
目标追踪API - 接收终端位姿数据，查询轨迹
"""
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import Optional, List, Dict
import logging
from datetime import datetime
import asyncio
import json

from utils.auth import get_current_user, get_current_teacher, get_current_admin
from utils.response import success, server_error, not_found
from service.tracking_service import tracking_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tracking", tags=["目标追踪"])

# ========== 请求模型 ==========

class Position(BaseModel):
    """位置坐标"""
    x: float
    y: float
    z: float

class Orientation(BaseModel):
    """姿态角度"""
    roll: float
    pitch: float
    yaw: float

class PoseData(BaseModel):
    """位姿数据"""
    device_id: str
    task_id: str
    timestamp: Optional[str] = None
    position: Position
    orientation: Orientation
    velocity: Optional[float] = 0
    status: Optional[str] = "tracking"  # tracking/lost

class BatchPoseData(BaseModel):
    """批量位姿数据"""
    device_id: str
    task_id: str
    data: List[dict]

# ========== 位姿数据接收 ==========

@router.post("/pose")
async def receive_pose(
    data: PoseData,
    current_user: dict = Depends(get_current_user)
):
    """接收终端位姿数据"""
    try:
        logger.info(f"📍 收到位姿数据: 设备={data.device_id}, 任务={data.task_id}")
        
        # 如果没有timestamp，设置当前时间
        if not data.timestamp:
            data.timestamp = datetime.now().isoformat()
        
        pose_dict = {
            "device_id": data.device_id,
            "task_id": data.task_id,
            "timestamp": data.timestamp,
            "position": {
                "x": data.position.x,
                "y": data.position.y,
                "z": data.position.z
            },
            "orientation": {
                "roll": data.orientation.roll,
                "pitch": data.orientation.pitch,
                "yaw": data.orientation.yaw
            },
            "velocity": data.velocity,
            "status": data.status
        }
        
        result = tracking_service.save_pose(
            device_id=data.device_id,
            task_id=data.task_id,
            data=pose_dict
        )
        
        if result:
            return success(message="位姿数据接收成功", data={
                "device_id": data.device_id,
                "timestamp": data.timestamp,
                "points_count": 1
            })
        else:
            return server_error(message="位姿数据保存失败")
    except Exception as e:
        logger.error(f"❌ 处理位姿数据失败: {e}")
        return server_error(message=str(e))

@router.post("/pose/batch")
async def receive_batch_pose(
    data: BatchPoseData,
    current_user: dict = Depends(get_current_user)
):
    """批量接收位姿数据"""
    try:
        logger.info(f"📦 收到批量位姿数据: 设备={data.device_id}, 任务={data.task_id}, 数量={len(data.data)}")
        
        success_count = 0
        for pose in data.data:
            # 确保有timestamp
            if 'timestamp' not in pose:
                pose['timestamp'] = datetime.now().isoformat()
            
            result = tracking_service.save_pose(
                device_id=data.device_id,
                task_id=data.task_id,
                data=pose
            )
            if result:
                success_count += 1
        
        return success(message=f"批量接收成功 {success_count}/{len(data.data)}", data={
            "device_id": data.device_id,
            "total": len(data.data),
            "success": success_count,
            "failed": len(data.data) - success_count
        })
    except Exception as e:
        logger.error(f"❌ 处理批量位姿数据失败: {e}")
        return server_error(message=str(e))

# ========== 实时位置查询 ==========

@router.get("/current/{device_id}")
async def get_current_position(
    device_id: str,
    current_user: dict = Depends(get_current_teacher)
):
    """获取设备当前位置"""
    try:
        position = tracking_service.get_current_position(device_id)
        if position:
            return success(data=position)
        else:
            return not_found(message="暂无位置数据")
    except Exception as e:
        logger.error(f"❌ 获取当前位置失败: {e}")
        return server_error(message=str(e))

# ========== 轨迹查询 ==========

@router.get("/trajectory")
async def get_trajectory(
    device_id: Optional[str] = Query(None, description="设备ID"),
    task_id: Optional[str] = Query(None, description="任务ID"),
    start_time: Optional[str] = Query(None, description="开始时间"),
    end_time: Optional[str] = Query(None, description="结束时间"),
    limit: int = Query(1000, ge=1, le=10000, description="返回点数"),
    current_user: dict = Depends(get_current_teacher)
):
    """获取轨迹数据"""
    try:
        trajectory = tracking_service.get_trajectory(
            device_id=device_id,
            task_id=task_id,
            start_time=start_time,
            end_time=end_time,
            limit=limit
        )
        
        return success(data={
            "total": len(trajectory),
            "points": trajectory
        })
    except Exception as e:
        logger.error(f"❌ 获取轨迹失败: {e}")
        return server_error(message=str(e))

# ========== 轨迹统计 ==========

@router.get("/summary")
async def get_trajectory_summary(
    device_id: Optional[str] = Query(None, description="设备ID"),
    task_id: Optional[str] = Query(None, description="任务ID"),
    days: int = Query(7, ge=1, le=30, description="最近天数"),
    current_user: dict = Depends(get_current_teacher)
):
    """获取轨迹统计摘要"""
    try:
        summaries = tracking_service.get_trajectory_summary(
            device_id=device_id,
            task_id=task_id,
            days=days
        )
        
        return success(data={
            "total": len(summaries),
            "summaries": summaries
        })
    except Exception as e:
        logger.error(f"❌ 获取轨迹摘要失败: {e}")
        return server_error(message=str(e))

# ========== 任务结束保存轨迹 ==========

@router.post("/trajectory/save/{task_id}")
async def save_trajectory(
    task_id: str,
    device_id: str = Query(..., description="设备ID"),
    current_user: dict = Depends(get_current_teacher)
):
    """任务结束时保存完整轨迹"""
    try:
        success = tracking_service.save_trajectory(
            device_id=device_id,
            task_id=task_id
        )
        
        if success:
            return success(message="轨迹保存成功")
        else:
            return server_error(message="轨迹保存失败（数据点不足）")
    except Exception as e:
        logger.error(f"❌ 保存轨迹失败: {e}")
        return server_error(message=str(e))

# ========== WebSocket实时轨迹流 ==========

@router.websocket("/ws/{device_id}")
async def websocket_tracking(websocket: WebSocket, device_id: str):
    """WebSocket实时轨迹流"""
    await websocket.accept()
    logger.info(f"🔌 轨迹WebSocket连接: {device_id}")
    
    try:
        while True:
            # 获取最新位置
            position = tracking_service.get_current_position(device_id)
            
            if position:
                await websocket.send_json({
                    "type": "position_update",
                    "device_id": device_id,
                    "data": position,
                    "timestamp": datetime.now().isoformat()
                })
            else:
                await websocket.send_json({
                    "type": "heartbeat",
                    "device_id": device_id,
                    "timestamp": datetime.now().isoformat()
                })
            
            # 每秒更新一次
            await asyncio.sleep(1)
            
            # 接收客户端消息（保持连接）
            try:
                message = await asyncio.wait_for(websocket.receive_text(), timeout=0.1)
                logger.debug(f"收到WebSocket消息: {message}")
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"WebSocket接收错误: {e}")
                break
                
    except WebSocketDisconnect:
        logger.info(f"🔌 轨迹WebSocket断开: {device_id}")
    except Exception as e:
        logger.error(f"❌ 轨迹WebSocket错误: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass

# ========== 获取所有在线设备 ==========

@router.get("/online-devices")
async def get_online_devices(
    current_user: dict = Depends(get_current_teacher)
):
    """获取所有有实时轨迹的设备"""
    try:
        # 从缓存中获取最近10秒内有数据的设备
        online = []
        for device_id, pos in tracking_service.current_positions.items():
            try:
                last_time = datetime.fromisoformat(pos['timestamp'])
                if (datetime.now() - last_time).total_seconds() < 10:
                    online.append({
                        "device_id": device_id,
                        "last_position": pos,
                        "last_seen": pos['timestamp']
                    })
            except:
                continue
        
        return success(data={
            "total": len(online),
            "devices": online
        })
    except Exception as e:
        logger.error(f"❌ 获取在线设备失败: {e}")
        return server_error(message=str(e))
