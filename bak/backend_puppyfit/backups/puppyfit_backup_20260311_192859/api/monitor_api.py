"""
实时监控API - 阶段二
包含：WebSocket实时监控、开始/停止监控、监控历史
"""
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import JSONResponse
from typing import Optional, List
from pydantic import BaseModel
import json
import logging
import sqlite3
from datetime import datetime

from utils.auth import get_current_user, get_current_teacher, get_current_admin
from utils.response import success, not_found, server_error, forbidden
from service.monitor_service import monitor_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/monitor", tags=["实时监控"])

# ========== 请求模型 ==========

class StartMonitorRequest(BaseModel):
    student_id: str
    device_id: Optional[str] = None

class StopMonitorRequest(BaseModel):
    session_id: str

class MonitorDataPoint(BaseModel):
    count: int = 0
    pose_state: Optional[str] = None
    confidence: Optional[float] = None
    heart_rate: Optional[int] = None
    calories: Optional[float] = None
    duration: Optional[int] = None
    target_count: Optional[int] = None
    progress: Optional[float] = None

# ========== WebSocket实时监控 ==========

@router.websocket("/ws/{student_id}")
async def websocket_monitor(websocket: WebSocket, student_id: str):
    """WebSocket实时监控连接"""
    await websocket.accept()
    logger.info(f"WebSocket连接建立: 学生 {student_id}")
    
    try:
        # 注册连接
        await monitor_service.register_websocket(student_id, websocket)
        
        # 发送连接成功消息
        await websocket.send_json({
            "type": "connection_established",
            "student_id": student_id,
            "timestamp": datetime.now().isoformat()
        })
        
        # 保持连接，接收心跳
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                if message.get("type") == "heartbeat":
                    await websocket.send_json({
                        "type": "heartbeat_ack",
                        "timestamp": datetime.now().isoformat()
                    })
                elif message.get("type") == "monitor_data":
                    # 终端上报的监控数据
                    session_id = message.get("session_id")
                    if session_id:
                        await monitor_service.save_monitor_data(session_id, message.get("data", {}))
            except:
                pass
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket连接断开: 学生 {student_id}")
    except Exception as e:
        logger.error(f"WebSocket错误: {e}")
    finally:
        # 注销连接
        await monitor_service.unregister_websocket(student_id, websocket)

# ========== 监控管理接口 ==========

@router.post("/start")
async def start_monitor(
    request: StartMonitorRequest,
    current_user: dict = Depends(get_current_teacher)
):
    """开始监控学生（教师端）"""
    try:
        teacher_id = current_user.get("user_id")
        teacher_name = current_user.get("name", "教师")
        
        # 检查学生是否存在
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        cursor.execute("SELECT real_name FROM users WHERE user_id = ? AND role='student'", (request.student_id,))
        student = cursor.fetchone()
        conn.close()
        
        if not student:
            return not_found(message="学生不存在")
        
        student_name = student[0] or "未知"
        
        # 开始监控会话
        session_id = await monitor_service.start_session(
            student_id=request.student_id,
            teacher_id=teacher_id,
            device_id=request.device_id
        )
        
        # 记录审计日志
        try:
            audit_conn = sqlite3.connect('audit_logs.db')
            audit_cursor = audit_conn.cursor()
            audit_cursor.execute("""
                INSERT INTO audit_logs 
                (operator_name, action_type, target_type, target_id, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                teacher_name,
                "开始监控",
                "student",
                request.student_id,
                f"学生: {student_name}",
                datetime.now().isoformat()
            ))
            audit_conn.commit()
            audit_conn.close()
        except:
            pass
        
        return success(data={
            "session_id": session_id,
            "student_id": request.student_id,
            "student_name": student_name,
            "start_time": datetime.now().isoformat()
        }, message="开始监控成功")
        
    except Exception as e:
        logger.error(f"开始监控失败: {e}")
        return server_error(message=str(e))

@router.post("/stop")
async def stop_monitor(
    request: StopMonitorRequest,
    current_user: dict = Depends(get_current_teacher)
):
    """停止监控"""
    try:
        await monitor_service.end_session(request.session_id)
        return success(message="停止监控成功")
        
    except Exception as e:
        logger.error(f"停止监控失败: {e}")
        return server_error(message=str(e))

@router.post("/data/{session_id}")
async def report_monitor_data(
    session_id: str,
    data: MonitorDataPoint,
    current_user: dict = Depends(get_current_user)
):
    """上报监控数据（终端或测试用）"""
    try:
        await monitor_service.save_monitor_data(session_id, data.dict())
        return success(message="数据上报成功")
        
    except Exception as e:
        logger.error(f"数据上报失败: {e}")
        return server_error(message=str(e))

# ========== 查询接口 ==========

@router.get("/active")
async def get_active_monitors(
    student_id: Optional[str] = None,
    current_user: dict = Depends(get_current_teacher)
):
    """获取当前活跃的监控会话"""
    try:
        teacher_id = current_user.get("user_id")
        sessions = await monitor_service.get_active_sessions(teacher_id, student_id)
        
        # 获取学生姓名
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        for session in sessions:
            cursor.execute("SELECT real_name FROM users WHERE user_id = ?", (session['student_id'],))
            student = cursor.fetchone()
            session['student_name'] = student[0] if student else "未知"
        
        conn.close()
        
        return success(data={
            "total": len(sessions),
            "sessions": sessions
        })
        
    except Exception as e:
        logger.error(f"获取活跃监控失败: {e}")
        return server_error(message=str(e))

@router.get("/history/{student_id}")
async def get_monitor_history(
    student_id: str,
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(get_current_teacher)
):
    """获取学生的监控历史"""
    try:
        sessions = await monitor_service.get_session_history(student_id, limit)
        
        # 获取学生姓名
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        cursor.execute("SELECT real_name FROM users WHERE user_id = ?", (student_id,))
        student = cursor.fetchone()
        student_name = student[0] if student else "未知"
        conn.close()
        
        return success(data={
            "student_id": student_id,
            "student_name": student_name,
            "total": len(sessions),
            "sessions": sessions
        })
        
    except Exception as e:
        logger.error(f"获取监控历史失败: {e}")
        return server_error(message=str(e))

@router.get("/session/{session_id}/data")
async def get_session_data(
    session_id: str,
    limit: int = Query(1000, ge=1, le=5000),
    current_user: dict = Depends(get_current_teacher)
):
    """获取监控会话的详细数据"""
    try:
        data = await monitor_service.get_session_data(session_id, limit)
        return success(data={
            "session_id": session_id,
            "total": len(data),
            "data": data
        })
        
    except Exception as e:
        logger.error(f"获取监控数据失败: {e}")
        return server_error(message=str(e))

# ========== 模拟数据生成（测试用） ==========

@router.post("/simulate/{session_id}")
async def simulate_monitor_data(
    session_id: str,
    current_user: dict = Depends(get_current_admin)
):
    """模拟生成监控数据（仅管理员测试用）"""
    import asyncio
    import random
    
    try:
        # 获取会话信息
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        cursor.execute("SELECT student_id FROM monitor_sessions WHERE session_id = ?", (session_id,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return not_found(message="会话不存在")
        
        student_id = row[0]
        
        # 模拟30秒数据，每秒生成一个点
        for i in range(30):
            data = {
                "timestamp": datetime.now().isoformat(),
                "count": i,
                "pose_state": random.choice(["up", "down", "idle"]),
                "confidence": round(random.uniform(0.7, 0.99), 2),
                "heart_rate": random.randint(70, 120),
                "calories": round(i * 0.5, 1),
                "duration": i,
                "target_count": 30,
                "progress": round(i / 30 * 100, 1)
            }
            
            await monitor_service.save_monitor_data(session_id, data)
            await asyncio.sleep(0.1)  # 快速生成
        
        return success(message="模拟数据生成成功")
        
    except Exception as e:
        logger.error(f"模拟数据失败: {e}")
        return server_error(message=str(e))
