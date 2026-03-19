"""
目标追踪API - 接收终端位姿数据，查询轨迹
"""
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import Optional, List, Dict
import logging
from datetime import datetime
import asyncio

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

class TrajectoryQuery(BaseModel):
    """轨迹查询参数"""
    device_id: Optional[str] = None
    task_id: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None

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
        
        # 转换为字典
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

# ========== 批量位姿数据接收 ==========

class BatchPoseData(BaseModel):
    """批量位姿数据"""
    device_id: str
    task_id: str
    data: List[dict]  # 位姿数据列表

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
    start_time: Optional[str] = Query(None, description="开始时间 (YYYY-MM-DD HH:MM:SS)"),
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
            "device_id": device_id,
            "task_id": task_id,
            "points": trajectory
        })
    except Exception as e:
        logger.error(f"❌ 获取轨迹失败: {e}")
        return server_error(message=str(e))

# ========== 轨迹统计摘要 ==========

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
        logger.info(f"💾 保存轨迹: 设备={device_id}, 任务={task_id}")
        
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

# ========== 获取轨迹统计信息 ==========

@router.get("/stats/{device_id}")
async def get_device_stats(
    device_id: str,
    days: int = Query(7, ge=1, le=30),
    current_user: dict = Depends(get_current_teacher)
):
    """获取设备运动统计"""
    try:
        # 获取最近几天的轨迹摘要
        summaries = tracking_service.get_trajectory_summary(
            device_id=device_id,
            days=days
        )
        
        if not summaries:
            return success(data={
                "device_id": device_id,
                "total_tasks": 0,
                "total_distance": 0,
                "total_duration": 0,
                "avg_velocity": 0,
                "max_velocity": 0
            })
        
        # 计算统计
        total_tasks = len(summaries)
        total_distance = sum(s.get('distance', 0) for s in summaries)
        total_duration = sum(s.get('duration', 0) for s in summaries)
        avg_velocity = total_distance / total_duration if total_duration > 0 else 0
        max_velocity = max((s.get('max_velocity', 0) for s in summaries), default=0)
        
        return success(data={
            "device_id": device_id,
            "days": days,
            "total_tasks": total_tasks,
            "total_distance": round(total_distance, 2),
            "total_duration": total_duration,
            "avg_velocity": round(avg_velocity, 2),
            "max_velocity": round(max_velocity, 2),
            "details": summaries
        })
    except Exception as e:
        logger.error(f"❌ 获取设备统计失败: {e}")
        return server_error(message=str(e))

# ========== 删除轨迹数据 ==========

@router.delete("/trajectory/{task_id}")
async def delete_trajectory(
    task_id: str,
    device_id: str = Query(..., description="设备ID"),
    current_user: dict = Depends(get_current_admin)
):
    """删除轨迹数据（仅管理员）"""
    try:
        # 这里需要添加删除逻辑
        # 简单实现：可以从tracking_data和tracking_trajectory表中删除
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 删除轨迹点
        cursor.execute("DELETE FROM tracking_data WHERE device_id = ? AND task_id = ?", 
                      (device_id, task_id))
        points_deleted = cursor.rowcount
        
        # 删除轨迹摘要
        cursor.execute("DELETE FROM tracking_trajectory WHERE device_id = ? AND task_id = ?", 
                      (device_id, task_id))
        summary_deleted = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        return success(message=f"已删除 {points_deleted} 个轨迹点, {summary_deleted} 条轨迹摘要")
    except Exception as e:
        logger.error(f"❌ 删除轨迹失败: {e}")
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
