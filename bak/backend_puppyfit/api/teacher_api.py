"""
教师端 API - 发布任务、查看成绩、修改成绩、资料管理
完全符合前端文档 v6.0 要求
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
import json

from data_model.database import get_db
from service.user_service import UserService
from service.device_service import DeviceService
from service.review_service import ReviewService
from database_models import db_manager
from utils.response import success, not_found, server_error, unauthorized, forbidden
from utils.auth import get_current_user, get_current_teacher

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
    """创建任务请求（通用模板）"""
    title: str
    deadline: str
    exercises: List[ExerciseItem]
    semester_id: Optional[int] = None

class AssignTaskRequest(BaseModel):
    """定向任务发布请求（指定学生和设备）"""
    title: str
    deadline: str
    user_id: str
    device_id: str
    exercises: List[ExerciseItem]
    semester_id: Optional[int] = None

class ScoreModifyRequest(BaseModel):
    """修改成绩请求"""
    record_id: int
    exercise_type: str
    new_score: int
    reason: Optional[str] = None

class TeacherUpdateRequest(BaseModel):
    """教师更新资料请求"""
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    employeeId: Optional[str] = None
    school: Optional[str] = None
    subject: Optional[str] = None
    classNum: Optional[str] = None

# ========== 任务管理接口 ==========

@router.post("/publish_task")
async def publish_task(
    task: TaskCreate,
    current_user: dict = Depends(get_current_user)
):
    """教师发布通用任务模板（兼容旧版）"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")
        
        teacher_id = current_user.get("user_id")
        
        # 生成任务ID
        import time
        task_id = f"task_{int(time.time()*1000)}"
        
        # 保存到数据库
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 检查tasks表是否有exercises字段
        cursor.execute("PRAGMA table_info(tasks)")
        columns = [col[1] for col in cursor.fetchall()]
        
        exercises_json = json.dumps([e.dict() for e in task.exercises], ensure_ascii=False)
        
        if 'exercises' in columns:
            # 新版表结构
            cursor.execute("""
                INSERT INTO tasks 
                (task_id, title, deadline, exercises, teacher_id, status, created_at) 
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                task_id, task.title, task.deadline, exercises_json, 
                teacher_id, 'pending', datetime.now().isoformat()
            ))
        else:
            # 旧版表结构 - 只取第一个运动
            first_exercise = task.exercises[0] if task.exercises else None
            if not first_exercise:
                conn.close()
                return server_error(message="请至少添加一个运动项目")
            
            # 运动类型中文转英文
            exercise_type_map = {
                "仰卧起坐": "sit_up",
                "引体向上": "pull_up", 
                "俯卧撑": "push_up",
                "跑步": "run",
                "跳绳": "jump_rope"
            }
            exercise_type = exercise_type_map.get(first_exercise.type, first_exercise.type)
            
            cursor.execute("""
                INSERT INTO tasks 
                (task_id, title, deadline, exercise_type, target_count, duration_limit, 
                 user_id, device_id, status, created_at) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task_id, task.title, task.deadline, exercise_type, 
                first_exercise.target, 60, None, None, 
                'pending', datetime.now().isoformat()
            ))
        
        conn.commit()
        conn.close()
        
        # 返回给前端
        return success(data={
            "id": task_id,
            "title": task.title,
            "deadline": task.deadline,
            "createdAt": datetime.now().strftime("%Y-%m-%d"),
            "exercises": [e.dict() for e in task.exercises]
        }, message="发布成功")
        
    except Exception as e:
        logger.error(f"发布任务失败: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

@router.post("/assign_task")
async def assign_task(
    task: AssignTaskRequest,
    current_user: dict = Depends(get_current_user)
):
    """教师定向发布任务 - 指定学生和设备"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")
        
        teacher_id = current_user.get("user_id")
        
        # 验证学生是否存在
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        cursor.execute("SELECT real_name FROM users WHERE user_id = ? AND role='student'", (task.user_id,))
        student = cursor.fetchone()
        if not student:
            conn.close()
            return not_found(message="学生不存在")
        student_name = student[0] or "未知"
        
        # 验证设备是否存在且已绑定该学生
        cursor.execute("""
            SELECT d.device_name FROM devices d
            JOIN device_bindings b ON d.device_id = b.device_id
            WHERE d.device_id = ? AND b.user_id = ? AND b.bind_status = 'active'
        """, (task.device_id, task.user_id))
        device = cursor.fetchone()
        if not device:
            conn.close()
            return not_found(message="设备不存在或未绑定该学生")
        device_name = device[0] or task.device_id
        
        # 生成任务ID
        import time
        task_id = f"task_{int(time.time()*1000)}"
        
        # 检查tasks表结构
        cursor.execute("PRAGMA table_info(tasks)")
        columns = [col[1] for col in cursor.fetchall()]
        
        exercises_json = json.dumps([e.dict() for e in task.exercises], ensure_ascii=False)
        
        if 'exercises' in columns:
            # 新版表结构
            cursor.execute("""
                INSERT INTO tasks 
                (task_id, title, deadline, exercises, user_id, device_id, teacher_id, status, created_at) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task_id, task.title, task.deadline, exercises_json, 
                task.user_id, task.device_id, teacher_id, 'pending', datetime.now().isoformat()
            ))
        else:
            # 旧版表结构 - 需要扩展
            # 先尝试添加user_id和device_id字段（如果不存在）
            try:
                cursor.execute("ALTER TABLE tasks ADD COLUMN user_id TEXT")
            except:
                pass
            try:
                cursor.execute("ALTER TABLE tasks ADD COLUMN device_id TEXT")
            except:
                pass
            
            # 只取第一个运动
            first_exercise = task.exercises[0] if task.exercises else None
            if not first_exercise:
                conn.close()
                return server_error(message="请至少添加一个运动项目")
            
            # 运动类型中文转英文
            exercise_type_map = {
                "仰卧起坐": "sit_up",
                "引体向上": "pull_up", 
                "俯卧撑": "push_up",
                "跑步": "run",
                "跳绳": "jump_rope"
            }
            exercise_type = exercise_type_map.get(first_exercise.type, first_exercise.type)
            
            cursor.execute("""
                INSERT INTO tasks 
                (task_id, title, deadline, exercise_type, target_count, duration_limit, 
                 user_id, device_id, status, created_at) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task_id, task.title, task.deadline, exercise_type, 
                first_exercise.target, 60, task.user_id, task.device_id, 
                'pending', datetime.now().isoformat()
            ))
        
        conn.commit()
        conn.close()
        
        # 返回给前端
        return success(data={
            "task_id": task_id,
            "title": task.title,
            "deadline": task.deadline,
            "user_id": task.user_id,
            "user_name": student_name,
            "device_id": task.device_id,
            "device_name": device_name,
            "exercises": [e.dict() for e in task.exercises],
            "status": "created",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }, message="任务下发成功")
        
    except Exception as e:
        logger.error(f"定向发布任务失败: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

@router.get("/tasks")
async def get_tasks(
    current_user: dict = Depends(get_current_user),
    status: Optional[str] = Query(None, description="任务状态: created/running/finished"),
    user_id: Optional[str] = None,
    device_id: Optional[str] = None,
    limit: int = 50
):
    """获取任务列表（支持按学生和设备筛选）"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")

        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 检查表结构
        cursor.execute("PRAGMA table_info(tasks)")
        columns = [col[1] for col in cursor.fetchall()]
        
        # 构建查询
        query = """
            SELECT 
                t.*,
                u.real_name as user_real_name,
                u.username as user_username,
                d.device_name
            FROM tasks t
            LEFT JOIN users u ON t.user_id = u.user_id
            LEFT JOIN devices d ON t.device_id = d.device_id
            WHERE 1=1
        """
        
        params = []
        if status:
            query += " AND t.status = ?"
            params.append(status)
        if user_id:
            query += " AND t.user_id = ?"
            params.append(user_id)
        if device_id:
            query += " AND t.device_id = ?"
            params.append(device_id)
        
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
            task = dict(row)
            user_name = task.get('user_real_name') or task.get('user_username') or "未知"
            
            # 处理exercises字段
            if 'exercises' in task and task['exercises']:
                try:
                    exercises = json.loads(task['exercises'])
                except:
                    exercises = []
            else:
                # 从旧字段构建exercises
                exercise_type_en = task.get('exercise_type', '')
                exercise_type_cn = exercise_type_map.get(exercise_type_en, exercise_type_en)
                exercises = [{
                    "type": exercise_type_cn,
                    "target": task.get('target_count', 30),
                    "unit": "个",
                    "weight": 1.0
                }] if exercise_type_en else []

            tasks.append({
                "task_id": task.get('task_id'),
                "title": task.get('title'),
                "deadline": task.get('deadline'),
                "user_id": task.get('user_id'),
                "user_name": user_name,
                "device_id": task.get('device_id'),
                "device_name": task.get('device_name') or task.get('device_id'),
                "exercises": exercises,
                "target_count": task.get('target_count'),
                "duration_limit": task.get('duration_limit'),
                "status": task.get('status') or "created",
                "current_count": 0,
                "created_at": task.get('created_at')[:10] if task.get('created_at') else ""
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
    current_user: dict = Depends(get_current_user)
):
    """获取待审核任务"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")

        conn = sqlite3.connect('workout_records.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 检查表结构
        cursor.execute("PRAGMA table_info(workout_records)")
        columns = [col[1] for col in cursor.fetchall()]
        
        # 查询待审核的记录
        if 'status' in columns:
            cursor.execute("""
                SELECT * FROM workout_records 
                WHERE status = 'manual' OR status = 'pending'
                ORDER BY created_at DESC
                LIMIT 50
            """)
        else:
            cursor.execute("""
                SELECT * FROM workout_records 
                ORDER BY created_at DESC
                LIMIT 50
            """)
        
        rows = cursor.fetchall()
        
        tasks = []
        for row in rows:
            record = dict(row)
            
            # 获取学生姓名
            student_name = "未知"
            if record.get('user_id'):
                try:
                    conn2 = sqlite3.connect('puppy.db')
                    cursor2 = conn2.cursor()
                    cursor2.execute("SELECT real_name FROM users WHERE user_id = ?", (record['user_id'],))
                    name_row = cursor2.fetchone()
                    if name_row:
                        student_name = name_row[0]
                    conn2.close()
                except:
                    pass
            
            tasks.append({
                "task_id": record.get('task_id'),
                "user_id": record.get('user_id'),
                "user_name": student_name,
                "exercise_type": "仰卧起坐",
                "target_count": record.get('target_count') or 30,
                "current_count": record.get('final_count') or 0,
                "status": record.get('status') or "pending",
                "created_at": record.get('created_at')[:10] if record.get('created_at') else ""
            })
        
        conn.close()
        
        return success(data={
            "total": len(tasks),
            "tasks": tasks
        })

    except Exception as e:
        logger.error(f"获取待审核任务失败: {e}")
        return server_error(message=str(e))

# ========== 成绩管理接口 ==========

@router.post("/update_score")
async def update_score(
    request: ScoreModifyRequest,
    request_obj: Request,
    current_user: dict = Depends(get_current_user)
):
    """修改学生成绩"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")

        # 获取教师姓名
        teacher_name = current_user.get("name", "教师")
        
        conn = sqlite3.connect('workout_records.db')
        cursor = conn.cursor()
        
        # 检查表结构
        cursor.execute("PRAGMA table_info(workout_records)")
        columns = [col[1] for col in cursor.fetchall()]
        
        # 查询原记录
        cursor.execute("SELECT * FROM workout_records WHERE id = ?", (request.record_id,))
        record = cursor.fetchone()
        if not record:
            conn.close()
            return not_found(message="记录未找到")
        
        # 获取列名
        cursor.execute("PRAGMA table_info(workout_records)")
        col_names = [col[1] for col in cursor.fetchall()]
        record_dict = dict(zip(col_names, record))
        
        old_score = record_dict.get('final_count', 0)
        
        # 更新成绩
        if 'results' in columns:
            # 新版表结构 - 需要解析results
            results = json.loads(record_dict.get('results') or '[]')
            for item in results:
                if item.get('type') == request.exercise_type:
                    item['score'] = request.new_score
                    break
            new_results = json.dumps(results, ensure_ascii=False)
            
            # 重新计算总分
            total_score = 0
            for item in results:
                total_score += item.get('score', 0) * item.get('weight', 1.0)
            
            cursor.execute("""
                UPDATE workout_records 
                SET final_count = ?, results = ?, total_score = ? 
                WHERE id = ?
            """, (request.new_score, new_results, total_score, request.record_id))
        else:
            # 旧版表结构
            cursor.execute("""
                UPDATE workout_records 
                SET final_count = ? 
                WHERE id = ?
            """, (request.new_score, request.record_id))
        
        conn.commit()
        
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
                "modify_score",
                "workout_record",
                str(request.record_id),
                request.reason or f"将成绩从{old_score}修改为{request.new_score}",
                datetime.now().isoformat()
            ))
            audit_conn.commit()
            audit_conn.close()
        except Exception as log_e:
            logger.error(f"记录审计日志失败: {log_e}")
        
        conn.close()
        
        return success(message="成绩修改成功", data={"new_score": request.new_score})

    except Exception as e:
        logger.error(f"修改成绩失败: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

# ========== 学生管理接口 ==========

@router.get("/students")
async def get_students(current_user: dict = Depends(get_current_user)):
    """获取学生列表 - 修复total_score字段缺失"""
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
        conn.close()
        
        # 获取每个学生的成绩
        conn2 = sqlite3.connect('workout_records.db')
        cursor2 = conn2.cursor()
        
        # 检查workout_records表结构
        cursor2.execute("PRAGMA table_info(workout_records)")
        workout_columns = [col[1] for col in cursor2.fetchall()]
        
        for student in students:
            student_id = student['id']
            
            # 计算平均分
            if 'total_score' in workout_columns:
                cursor2.execute("""
                    SELECT AVG(total_score) FROM workout_records 
                    WHERE user_id = ?
                """, (student_id,))
                avg_row = cursor2.fetchone()
                student['avgScore'] = round(avg_row[0], 1) if avg_row and avg_row[0] else 0
            else:
                # 如果没有total_score，用final_count和target_count计算
                cursor2.execute("""
                    SELECT final_count, target_count FROM workout_records 
                    WHERE user_id = ?
                """, (student_id,))
                rows = cursor2.fetchall()
                if rows:
                    total_percentage = 0
                    for row in rows:
                        target = row[1] or 30
                        score = row[0] or 0
                        total_percentage += (score / target * 100) if target > 0 else 0
                    avg_score = total_percentage / len(rows) if rows else 0
                    student['avgScore'] = round(avg_score, 1)
                else:
                    student['avgScore'] = 0
            
            # 获取最近的任务记录
            if 'results' in workout_columns and 'total_score' in workout_columns:
                cursor2.execute("""
                    SELECT id, task_id, completed_at, results, total_score
                    FROM workout_records 
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                    LIMIT 5
                """, (student_id,))
            else:
                cursor2.execute("""
                    SELECT id, task_id, created_at, final_count, target_count
                    FROM workout_records 
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                    LIMIT 5
                """, (student_id,))
            
            records = cursor2.fetchall()
            
            task_records = []
            for r in records:
                if 'results' in workout_columns and len(r) >= 5:
                    results = json.loads(r[3]) if r[3] else []
                    task_records.append({
                        "id": r[0],
                        "taskId": r[1],
                        "studentId": student_id,
                        "completedAt": r[2][:10] if r[2] else "",
                        "results": results,
                        "totalScore": r[4] or 0,
                        "taskTitle": f"运动任务 {r[2][:10] if r[2] else ''}"
                    })
                else:
                    # 旧版表结构
                    results = [{
                        "type": "仰卧起坐",
                        "score": r[3] or 0,
                        "target": r[4] or 30
                    }]
                    target = r[4] or 30
                    score = r[3] or 0
                    total_score = round((score / target * 100), 1) if target > 0 else 0
                    
                    task_records.append({
                        "id": r[0],
                        "taskId": r[1],
                        "studentId": student_id,
                        "completedAt": r[2][:10] if r[2] else "",
                        "results": results,
                        "totalScore": total_score,
                        "taskTitle": f"运动任务 {r[2][:10] if r[2] else ''}"
                    })
            
            student['taskRecords'] = task_records
        
        conn2.close()

        return success(data=students)

    except Exception as e:
        logger.error(f"获取学生列表失败: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

# ========== 学生设备查询接口 ==========

@router.get("/student/{user_id}/devices")
async def get_student_devices(
    user_id: str,
    current_user: dict = Depends(get_current_teacher)
):
    """获取学生绑定的设备列表"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 验证学生存在
        cursor.execute("SELECT real_name FROM users WHERE user_id = ? AND role='student'", (user_id,))
        student = cursor.fetchone()
        if not student:
            conn.close()
            return not_found(message="学生不存在")
        
        # 查询学生绑定的设备
        cursor.execute("""
            SELECT d.*, b.relation_type, b.bind_time
            FROM devices d
            JOIN device_bindings b ON d.device_id = b.device_id
            WHERE b.user_id = ? AND b.bind_status = 'active'
            ORDER BY b.bind_time DESC
        """, (user_id,))
        
        rows = cursor.fetchall()
        devices = []
        for row in rows:
            device = dict(row)
            # 计算在线状态
            last_heartbeat = device.get('last_heartbeat')
            if last_heartbeat:
                try:
                    last_time = datetime.fromisoformat(last_heartbeat)
                    if datetime.now() - last_time < timedelta(minutes=5):
                        device['online_status'] = 'online'
                    else:
                        device['online_status'] = 'offline'
                except:
                    device['online_status'] = 'unknown'
            else:
                device['online_status'] = 'offline'
            devices.append(device)
        
        conn.close()
        
        return success(data={
            "user_id": user_id,
            "user_name": student['real_name'] or "未知",
            "total": len(devices),
            "devices": devices
        })
        
    except Exception as e:
        logger.error(f"获取学生设备失败: {e}")
        return server_error(message=str(e))

# ========== 成绩审核历史 ==========

@router.get("/records/{record_id}/history")
async def get_record_history(
    record_id: int,
    current_user: dict = Depends(get_current_user)
):
    """获取成绩修改历史"""
    try:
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

# ========== 运动项目管理（教师只读）==========

@router.get("/exercise-types")
async def get_teacher_exercise_types(
    current_user: dict = Depends(get_current_user)
):
    """获取运动项目列表（教师专用，只读）"""
    try:
        # 验证教师权限
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")
        
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM exercise_types ORDER BY name")
        rows = cursor.fetchall()
        
        exercise_types = []
        for row in rows:
            exercise_types.append({
                "id": row[0],
                "name": row[1],
                "unit": row[2],
                "description": row[3],
                "status": row[4]
            })
        
        conn.close()
        
        return success(data=exercise_types)
        
    except Exception as e:
        logger.error(f"教师获取运动项目失败: {e}")
        return server_error(message=str(e))

# ========== 教师资料管理 ==========

@router.get("/profile")
async def get_teacher_profile(
    current_user: dict = Depends(get_current_user)
):
    """获取教师个人资料"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")
        
        teacher_id = current_user.get("user_id")
        
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 查询教师基本信息
        cursor.execute("""
            SELECT 
                u.user_id as id,
                u.username,
                u.real_name as name,
                u.phone,
                u.email,
                t.employee_id,
                t.school,
                t.subject,
                t.class_num
            FROM users u
            LEFT JOIN teachers t ON u.user_id = t.user_id
            WHERE u.user_id = ? AND u.role = 'teacher'
        """, (teacher_id,))
        
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            return not_found(message="教师不存在")
        
        profile = dict(row)
        conn.close()
        
        return success(data=profile)
        
    except Exception as e:
        logger.error(f"获取教师资料失败: {e}")
        return server_error(message=str(e))

@router.post("/update")
async def update_teacher(
    request: TeacherUpdateRequest,
    current_user: dict = Depends(get_current_user)
):
    """更新教师资料 - 修复字段保存问题"""
    try:
        if current_user.get("role") != "teacher":
            return forbidden(message="权限不足")
        
        teacher_id = current_user.get("user_id")
        logger.info(f"更新教师资料: {teacher_id}, 请求数据: {request.dict()}")
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 确保必要列存在
        cursor.execute("PRAGMA table_info(users)")
        user_columns = [col[1] for col in cursor.fetchall()]
        
        cursor.execute("PRAGMA table_info(teachers)")
        teacher_columns = [col[1] for col in cursor.fetchall()]
        
        # 更新 users 表
        user_fields = []
        user_params = []
        
        if request.name is not None:
            user_fields.append("real_name = ?")
            user_params.append(request.name)
        if request.phone is not None:
            user_fields.append("phone = ?")
            user_params.append(request.phone)
        if request.email is not None:
            user_fields.append("email = ?")
            user_params.append(request.email)
        
        if user_fields:
            user_params.append(teacher_id)
            cursor.execute(f"""
                UPDATE users 
                SET {', '.join(user_fields)}
                WHERE user_id = ?
            """, user_params)
            conn.commit()
            logger.info(f"更新 users 表成功: {teacher_id}")
        
        # 检查 teachers 表是否有对应记录
        cursor.execute("SELECT id FROM teachers WHERE user_id = ?", (teacher_id,))
        teacher_row = cursor.fetchone()
        
        if teacher_row:
            # 更新 teachers 表
            teacher_fields = []
            teacher_params = []
            
            if request.name is not None and 'name' in teacher_columns:
                teacher_fields.append("name = ?")
                teacher_params.append(request.name)
            if request.employeeId is not None and 'employee_id' in teacher_columns:
                teacher_fields.append("employee_id = ?")
                teacher_params.append(request.employeeId)
            if request.phone is not None and 'phone' in teacher_columns:
                teacher_fields.append("phone = ?")
                teacher_params.append(request.phone)
            if request.school is not None and 'school' in teacher_columns:
                teacher_fields.append("school = ?")
                teacher_params.append(request.school)
            if request.subject is not None and 'subject' in teacher_columns:
                teacher_fields.append("subject = ?")
                teacher_params.append(request.subject)
            if request.classNum is not None and 'class_num' in teacher_columns:
                teacher_fields.append("class_num = ?")
                teacher_params.append(request.classNum)
            
            if teacher_fields:
                teacher_params.append(teacher_id)
                cursor.execute(f"""
                    UPDATE teachers 
                    SET {', '.join(teacher_fields)}
                    WHERE user_id = ?
                """, teacher_params)
                conn.commit()
                logger.info(f"更新 teachers 表成功: {teacher_id}")
        else:
            # 插入新的 teachers 记录
            if 'user_id' in teacher_columns:
                insert_fields = ['user_id', 'created_at']
                insert_values = [teacher_id, datetime.now().isoformat()]
                
                if request.name is not None and 'name' in teacher_columns:
                    insert_fields.append('name')
                    insert_values.append(request.name)
                if request.employeeId is not None and 'employee_id' in teacher_columns:
                    insert_fields.append('employee_id')
                    insert_values.append(request.employeeId)
                if request.phone is not None and 'phone' in teacher_columns:
                    insert_fields.append('phone')
                    insert_values.append(request.phone)
                if request.school is not None and 'school' in teacher_columns:
                    insert_fields.append('school')
                    insert_values.append(request.school)
                if request.subject is not None and 'subject' in teacher_columns:
                    insert_fields.append('subject')
                    insert_values.append(request.subject)
                if request.classNum is not None and 'class_num' in teacher_columns:
                    insert_fields.append('class_num')
                    insert_values.append(request.classNum)
                if 'status' in teacher_columns:
                    insert_fields.append('status')
                    insert_values.append('active')
                
                placeholders = ','.join(['?' for _ in insert_fields])
                field_names = ','.join(insert_fields)
                
                cursor.execute(f"""
                    INSERT INTO teachers ({field_names})
                    VALUES ({placeholders})
                """, insert_values)
                conn.commit()
                logger.info(f"插入 teachers 表成功: {teacher_id}")
        
        conn.close()
        
        return success(message="更新成功")
        
    except Exception as e:
        logger.error(f"更新教师资料失败: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))
