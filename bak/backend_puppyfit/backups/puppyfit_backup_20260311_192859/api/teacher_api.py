"""
教师端 API - 发布任务、查看成绩、修改成绩
完全符合前端文档 v2.0 要求
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timedelta
import uuid
import logging
import sqlite3

from data_model.database import get_db
from service.user_service import UserService
from service.device_service import DeviceService
from service.review_service import ReviewService
from database_models import db_manager
from utils.response import success, not_found, server_error, unauthorized, forbidden
from utils.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/teacher", tags=["教师端"])

# ========== 请求模型 ==========

class ExerciseItem(BaseModel):
    """运动项目"""
    type: str
    target: int
    unit: str
    weight: float

class TaskCreate(BaseModel):
    """创建任务请求"""
    title: str
    deadline: str
    exercises: List[ExerciseItem]
    semester_id: Optional[int] = None
    # 可选字段
    device_id: Optional[str] = "puppy_001"
    user_id: Optional[str] = None

class ScoreModifyRequest(BaseModel):
    """修改成绩请求"""
    record_id: int
    exercise_type: str
    new_score: int
    reason: Optional[str] = None

# ========== 任务管理接口 ==========

@router.post("/publish_task")
async def create_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """教师发布新任务"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")
        
        # 从token获取教师信息
        teacher_id = current_user.get("user_id")
        
        # 生成任务ID
        import time
        task_id = f"task_{int(time.time()*1000)}"
        
        # 保存到数据库
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 确保tasks表有合适的字段
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                task_id TEXT UNIQUE,
                title TEXT,
                deadline TEXT,
                exercises TEXT,
                semester_id INTEGER,
                teacher_id TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP
            )
        ''')
        
        # 将exercises转为JSON
        import json
        exercises_json = json.dumps([e.dict() for e in task.exercises], ensure_ascii=False)
        
        cursor.execute(
            """INSERT INTO tasks 
               (id, task_id, title, deadline, exercises, semester_id, teacher_id, created_at, status) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                task_id, task_id, task.title, task.deadline, 
                exercises_json, task.semester_id or 1, teacher_id,
                datetime.now().isoformat(), 'pending'
            )
        )
        conn.commit()
        conn.close()
        
        # 返回给前端
        return success(data={
            "id": task_id,
            "title": task.title,
            "deadline": task.deadline,
            "createdAt": datetime.now().strftime("%Y-%m-%d"),
            "exercises": [e.dict() for e in task.exercises]
        })
        
    except Exception as e:
        logger.error(f"创建任务失败: {e}")
        return server_error(message=str(e))

@router.get("/tasks")
async def get_tasks(
    current_user: dict = Depends(get_current_user),
    status: Optional[str] = Query(None, description="任务状态: created/running/finished"),
    user_id: Optional[str] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    """获取任务列表"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")

        # 连接数据库
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 查询任务，关联用户表获取学生姓名
        query = """
            SELECT 
                t.*,
                u.real_name as user_real_name,
                u.username as user_username
            FROM tasks t
            LEFT JOIN users u ON t.user_id = u.user_id
            WHERE 1=1
        """
        params = []

        if status:
            query += " AND t.status = ?"
            params.append(status)

        if user_id:
            query += " AND t.user_id = ?"
            params.append(user_id)

        query += " ORDER BY t.created_at DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()

        # 运动类型中英文映射
        exercise_type_map = {
            "sit_up": "仰卧起坐",
            "pull_up": "引体向上",
            "push_up": "俯卧撑",
            "run": "跑步",
            "jump_rope": "跳绳"
        }

        tasks = []
        for row in rows:
            # 获取学生姓名
            user_name = row['user_real_name'] or row['user_username'] or "未知"
            
            # 转换运动类型为中文
            exercise_type_en = row['exercise_type'] or ""
            exercise_type_cn = exercise_type_map.get(exercise_type_en, exercise_type_en)

            tasks.append({
                "task_id": row['task_id'],
                "device_id": row['device_id'] or "未知设备",
                "user_id": row['user_id'],
                "user_name": user_name,
                "exercise_type": exercise_type_cn,
                "target_count": row['target_count'],
                "duration_limit": row['duration_limit'],
                "status": row['status'] or "created",
                "current_count": 0,
                "created_at": row['created_at'][:10] if row['created_at'] else ""
            })

        conn.close()

        return success(data={
            "total": len(tasks),
            "limit": limit,
            "tasks": tasks
        })

    except Exception as e:
        logger.error(f"获取任务列表失败: {e}")
        return server_error(message=str(e))

@router.get("/pending_tasks")
async def get_pending_tasks(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取待审核任务 - 修复返回结构为 tasks 格式"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")

        conn = sqlite3.connect('workout_records.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 查询待审核的记录（status = 'manual' 或需要审核的）
        cursor.execute("""
            SELECT * FROM workout_records 
            WHERE status = 'manual' OR status = 'pending'
            ORDER BY created_at DESC
            LIMIT 50
        """)
        
        rows = cursor.fetchall()
        conn.close()
        
        # 转换为 tasks 格式
        tasks = []
        for row in rows:
            tasks.append({
                "task_id": row['task_id'],
                "user_id": row['user_id'],
                "user_name": "未知",  # 可以从users表查询
                "exercise_type": "仰卧起坐",  # 从task表获取
                "target_count": row['target_count'] or 30,
                "current_count": row['final_count'] or 0,
                "status": row['status'] or "pending",
                "created_at": row['created_at'][:10] if row['created_at'] else ""
            })
        
        return success(data={
            "total": len(tasks),
            "tasks": tasks
        })

    except Exception as e:
        logger.error(f"获取待审核任务失败: {e}")
        return server_error(message=str(e))

# ========== 成绩管理接口 ==========

@router.post("/modify_score")
async def modify_score(
    record_id: int,
    request: ScoreModifyRequest,
    request_obj: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """教师修改学生成绩"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")

        if record_id != request.record_id:
            return not_found(message="记录ID不匹配")

        service = ReviewService(db)

        # 获取教师姓名
        user_service = UserService(db)
        teacher = await user_service.get_user(current_user.get("user_id"))
        teacher_name = teacher.real_name if teacher else current_user.get("user_id")

        # 获取客户端信息
        client_host = request_obj.client.host if request_obj.client else None
        user_agent = request_obj.headers.get('user-agent')

        # 调用审核服务
        conn = sqlite3.connect('workout_records.db')
        cursor = conn.cursor()
        
        # 查询原记录
        cursor.execute("SELECT * FROM workout_records WHERE id = ?", (record_id,))
        record = cursor.fetchone()
        if not record:
            conn.close()
            return not_found(message="记录未找到")
        
        # 更新成绩
        cursor.execute("""
            UPDATE workout_records 
            SET final_count = ? 
            WHERE id = ?
        """, (request.new_score, record_id))
        conn.commit()
        
        # 记录审计日志
        try:
            audit_conn = sqlite3.connect('audit_logs.db')
            audit_cursor = audit_conn.cursor()
            audit_cursor.execute("""
                INSERT INTO audit_logs 
                (operator_name, action_type, target_type, target, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                teacher_name,
                "modify_score",
                "workout_record",
                str(record_id),
                request.reason or f"将成绩修改为 {request.new_score}",
                datetime.now().isoformat()
            ))
            audit_conn.commit()
            audit_conn.close()
        except:
            pass
        
        conn.close()

        return success(message="成绩修改成功", data={"new_score": request.new_score})

    except Exception as e:
        logger.error(f"修改成绩失败: {e}")
        return server_error(message=str(e))

@router.post("/update_score")
async def update_score_alias(
    request: ScoreModifyRequest,
    request_obj: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """修改学生成绩（前端别名）"""
    return await modify_score(request.record_id, request, request_obj, current_user, db)

# ========== 学生管理接口 ==========

@router.get("/students")
async def get_students(current_user: dict = Depends(get_current_user)):
    """获取学生列表"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")

        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 
                u.user_id as id,
                u.username as studentId,
                u.real_name as name,
                c.id as classId,
                c.name as className,
                u.parent_name as parentName,
                u.parent_phone as parentPhone,
                u.status,
                u.last_active as lastActive
            FROM users u
            LEFT JOIN classes c ON u.class_name = c.name
            WHERE u.role='student'
            ORDER BY u.real_name
        """)

        students = [dict(row) for row in cursor.fetchall()]
        
        # 计算每个学生的平均分
        conn2 = sqlite3.connect('workout_records.db')
        cursor2 = conn2.cursor()
        
        for student in students:
            cursor2.execute("""
                SELECT AVG(total_score) FROM workout_records 
                WHERE user_id = ?
            """, (student['id'],))
            avg = cursor2.fetchone()[0]
            student['avgScore'] = round(avg, 1) if avg else 0
            
            # 获取最近的任务记录
            cursor2.execute("""
                SELECT id, task_id, completed_at, results, total_score
                FROM workout_records 
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT 5
            """, (student['id'],))
            records = cursor2.fetchall()
            
            task_records = []
            for r in records:
                import json
                task_records.append({
                    "id": r[0],
                    "taskId": r[1],
                    "studentId": student['id'],
                    "completedAt": r[2][:10] if r[2] else "",
                    "results": json.loads(r[3]) if r[3] else [],
                    "totalScore": r[4] or 0,
                    "taskTitle": f"运动任务 {r[2][:10] if r[2] else ''}"
                })
            student['taskRecords'] = task_records
        
        conn.close()
        conn2.close()

        return success(data=students)

    except Exception as e:
        logger.error(f"获取学生列表失败: {e}")
        return server_error(message=str(e))
# ========== 成绩审核历史 ==========

@router.get("/records/{record_id}/history")
async def get_record_history(
    record_id: int,
    current_user: dict = Depends(get_current_user)
):
    """获取成绩修改历史"""
    try:
        # 校验权限
        if current_user.get("role") not in ["teacher", "admin"]:
            return forbidden(message="权限不足")
        
        conn = sqlite3.connect('audit_logs.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                id,
                operator_name as teacher_name,
                action_type,
                old_value,
                new_value,
                reason,
                created_at
            FROM audit_logs 
            WHERE target_type = 'workout_record' AND target_id = ?
            ORDER BY created_at DESC
        """, (str(record_id),))
        
        rows = cursor.fetchall()
        history = []
        for row in rows:
            import json
            old = json.loads(row[3]) if row[3] else {}
            new = json.loads(row[4]) if row[4] else {}
            
            history.append({
                "id": row[0],
                "teacher_name": row[1],
                "action": row[2],
                "old_score": old.get("final_count"),
                "new_score": new.get("final_count"),
                "reason": row[5],
                "created_at": row[6]
            })
        
        conn.close()
        
        return success(data={
            "record_id": record_id,
            "total": len(history),
            "history": history
        })
        
    except Exception as e:
        logger.error(f"获取修改历史失败: {e}")
        return server_error(message=str(e))
