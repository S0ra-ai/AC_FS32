"""
家长端 API
"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import datetime
from pydantic import BaseModel
import logging
import sqlite3

from data_model.database import get_db
from service.user_service import UserService
from database_models import db_manager
from utils.response import success, not_found, server_error, unauthorized, forbidden
from utils.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/parent", tags=["家长端"])

class UpdateParentRequest(BaseModel):
    user_id: Optional[str] = None
    name: Optional[str] = None
    parentName: Optional[str] = None
    avatar: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None

@router.get("/tasks")
async def get_tasks(current_user: dict = Depends(get_current_user)):
    """获取任务列表"""
    try:
        student_id = current_user.get("user_id")
        if not student_id:
            return unauthorized(message="未登录")
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 查询待办任务
        cursor.execute('''
            SELECT id, title, deadline, exercises, created_at 
            FROM tasks 
            WHERE status = 'pending' AND deadline >= date('now')
            ORDER BY deadline
        ''')
        pending_rows = cursor.fetchall()
        
        # 查询已完成任务
        conn2 = sqlite3.connect('workout_records.db')
        cursor2 = conn2.cursor()
        cursor2.execute('''
            SELECT id, task_id, completed_at, results, total_score 
            FROM workout_records 
            WHERE user_id = ?
            ORDER BY completed_at DESC
        ''', (student_id,))
        completed_rows = cursor2.fetchall()
        
        # 构建待办列表
        pending_tasks = []
        for row in pending_rows:
            import json
            exercises = json.loads(row[3]) if row[3] else []
            pending_tasks.append({
                "id": row[0],
                "title": row[1],
                "deadline": row[2],
                "createdAt": row[4][:10] if row[4] else "",
                "exercises": exercises
            })
        
        # 构建已完成列表
        completed_tasks = []
        for row in completed_rows:
            results = json.loads(row[3]) if row[3] else []
            completed_tasks.append({
                "id": row[0],
                "taskId": row[1],
                "studentId": student_id,
                "completedAt": row[2][:10] if row[2] else "",
                "results": results,
                "totalScore": row[4] or 0,
                "taskTitle": f"运动任务 {row[2][:10] if row[2] else ''}"
            })
        
        conn.close()
        conn2.close()
        
        return success(data={
            "pending": pending_tasks,
            "completed": completed_tasks,
            "currentSemester": "2025-2026学年第一学期"
        })
        
    except Exception as e:
        logger.error(f"获取任务列表失败: {e}")
        return server_error(message=str(e))

@router.post("/update")
async def update_parent(
    request: UpdateParentRequest, 
    request_obj: Request,
    current_user: dict = Depends(get_current_user)
):
    """更新家长资料 - 修复写后读不一致"""
    try:
        # 从token获取user_id
        user_id = request.user_id or current_user.get("user_id")
        if not user_id:
            return unauthorized(message="未登录")
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 确保必要列存在
        cursor.execute("PRAGMA table_info(users)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'phone' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN phone TEXT")
        if 'email' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN email TEXT")
        if 'parent_name' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN parent_name TEXT")
        
        # 动态构建更新语句
        update_fields = []
        params = []
        
        if request.name is not None:
            update_fields.append("real_name = ?")
            params.append(request.name)
        if request.parentName is not None:
            update_fields.append("parent_name = ?")
            params.append(request.parentName)
        if request.phone is not None:
            update_fields.append("phone = ?")
            params.append(request.phone)
        if request.email is not None:
            update_fields.append("email = ?")
            params.append(request.email)
        if request.avatar is not None:
            update_fields.append("avatar = ?")
            params.append(request.avatar)
        
        if update_fields:
            params.append(user_id)
            cursor.execute(f"""
                UPDATE users 
                SET {', '.join(update_fields)}
                WHERE user_id = ?
            """, params)
            conn.commit()
        
        # 立即查询最新数据返回
        cursor.execute("""
            SELECT 
                user_id,
                real_name,
                username,
                parent_name,
                phone,
                email,
                class_name
            FROM users 
            WHERE user_id = ?
        """, (user_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return success(data={
                "user_id": row[0],
                "name": row[1] or "",
                "username": row[2] or "",
                "parentName": row[3] or f"{row[1]}家长" if row[1] else "",
                "phone": row[4] or "",
                "email": row[5] or "",
                "classNum": row[6] or "",
                "studentId": user_id
            })
        
        return success(message="更新成功")
        
    except Exception as e:
        logger.error(f"更新家长资料失败: {e}")
        return server_error(message=str(e))

@router.get("/profile")
async def get_profile(current_user: dict = Depends(get_current_user)):
    """获取家长资料"""
    try:
        user_id = current_user.get("user_id")
        if not user_id:
            return unauthorized(message="未登录")
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                user_id,
                real_name,
                username,
                parent_name,
                phone,
                email,
                class_name
            FROM users 
            WHERE user_id = ?
        """, (user_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return success(data={
                "user_id": row[0],
                "name": row[1] or "",
                "username": row[2] or "",
                "parentName": row[3] or f"{row[1]}家长" if row[1] else "",
                "phone": row[4] or "",
                "email": row[5] or "",
                "classNum": row[6] or "",
                "studentId": user_id
            })
        
        return not_found(message="用户不存在")
        
    except Exception as e:
        logger.error(f"获取家长资料失败: {e}")
        return server_error(message=str(e))
