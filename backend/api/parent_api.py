"""
家长端 API
"""
from fastapi import APIRouter, Depends, Request

from typing import Optional
from datetime import datetime
from pydantic import BaseModel
import logging
import sqlite3
import json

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
def get_tasks(current_user: dict = Depends(get_current_user)):
    """获取任务列表 - 修复exercises字段缺失"""
    try:
        student_id = current_user.get("user_id")
        if not student_id:
            return unauthorized(message="未登录")
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 先检查表结构
        cursor.execute("PRAGMA table_info(tasks)")
        columns = [col[1] for col in cursor.fetchall()]
        
        # 查询待办任务
        if 'exercises' in columns:
            # 新版表结构（有exercises字段）
            cursor.execute('''
                SELECT id, title, deadline, exercises, created_at 
                FROM tasks 
                WHERE status = 'pending' AND deadline >= date('now')
                ORDER BY deadline
            ''')
            pending_rows = cursor.fetchall()
            
            pending_tasks = []
            for row in pending_rows:
                exercises = json.loads(row[3]) if row[3] else []
                pending_tasks.append({
                    "id": row[0],
                    "title": row[1],
                    "deadline": row[2],
                    "createdAt": row[4][:10] if row[4] else "",
                    "exercises": exercises
                })
        else:
            # 旧版表结构（使用exercise_type和target_count）
            cursor.execute('''
                SELECT id, title, deadline, exercise_type, target_count, created_at 
                FROM tasks 
                WHERE status = 'pending' AND deadline >= date('now')
                ORDER BY deadline
            ''')
            pending_rows = cursor.fetchall()
            
            pending_tasks = []
            for row in pending_rows:
                # 将单个运动包装成exercises格式
                exercise_type = row[3] or "仰卧起坐"
                target_count = row[4] or 30
                
                # 运动类型中英文映射
                exercise_type_map = {
                    "sit_up": "仰卧起坐",
                    "pull_up": "引体向上",
                    "push_up": "俯卧撑",
                    "run": "跑步",
                    "jump_rope": "跳绳"
                }
                exercise_type_cn = exercise_type_map.get(exercise_type, exercise_type)
                
                exercises = [{
                    "type": exercise_type_cn,
                    "target": target_count,
                    "unit": "个",
                    "weight": 1.0
                }]
                
                pending_tasks.append({
                    "id": row[0],
                    "title": row[1],
                    "deadline": row[2],
                    "createdAt": row[5][:10] if row[5] else "",
                    "exercises": exercises
                })
        
        # 查询已完成任务
        conn2 = sqlite3.connect('workout_records.db')
        cursor2 = conn2.cursor()
        
        # 检查workout_records表结构
        cursor2.execute("PRAGMA table_info(workout_records)")
        workout_columns = [col[1] for col in cursor2.fetchall()]
        
        if 'results' in workout_columns and 'total_score' in workout_columns:
            # 新版表结构
            cursor2.execute('''
                SELECT id, task_id, completed_at, results, total_score 
                FROM workout_records 
                WHERE user_id = ?
                ORDER BY completed_at DESC
            ''', (student_id,))
            completed_rows = cursor2.fetchall()
            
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
        else:
            # 旧版表结构
            cursor2.execute('''
                SELECT id, task_id, created_at, final_count, target_count 
                FROM workout_records 
                WHERE user_id = ?
                ORDER BY created_at DESC
            ''', (student_id,))
            completed_rows = cursor2.fetchall()
            
            completed_tasks = []
            for row in completed_rows:
                # 将单次成绩包装成results格式
                results = [{
                    "type": "仰卧起坐",
                    "score": row[3] or 0,
                    "target": row[4] or 30
                }]
                
                # 计算总分（百分比）
                target = row[4] or 30
                score = row[3] or 0
                total_score = round((score / target * 100), 1) if target > 0 else 0
                
                completed_tasks.append({
                    "id": row[0],
                    "taskId": row[1],
                    "studentId": student_id,
                    "completedAt": row[2][:10] if row[2] else "",
                    "results": results,
                    "totalScore": total_score,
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
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

@router.post("/update")
def update_parent(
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
def get_profile(current_user: dict = Depends(get_current_user)):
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
