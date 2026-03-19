"""
管理员接口 - 完全符合前端文档 v2.0 要求
包含：Dashboard、教师管理、学生管理、班级管理、运动项目管理、系统日志
所有数据存入数据库
"""
from fastapi import APIRouter, Depends, Query, Body

from sqlalchemy import text
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timedelta
import logging
import sqlite3
import hashlib

from data_model.database import get_db
from service.user_service import UserService
from service.device_service import DeviceService
from log_manager.audit_logger import audit_logger
from database_models import db_manager
from utils.response import success, not_found, server_error, unauthorized, forbidden
from utils.auth import get_current_admin, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["管理员"])

# ========== 请求模型 ==========

class AddTeacherRequest(BaseModel):
    """新增教师请求"""
    name: str
    employeeId: str
    phone: str
    classIds: Optional[List[int]] = []

class UpdateTeacherRequest(BaseModel):
    """更新教师请求"""
    id: int
    name: Optional[str] = None
    employeeId: Optional[str] = None
    phone: Optional[str] = None
    status: Optional[str] = None
    school: Optional[str] = None
    subject: Optional[str] = None
    classNum: Optional[str] = None

class ResetPasswordRequest(BaseModel):
    """重置密码请求"""
    id: int

class AddStudentRequest(BaseModel):
    """新增学生请求"""
    name: str
    studentId: str
    classId: int
    parentName: Optional[str] = None
    parentPhone: Optional[str] = None

class BatchStudentRequest(BaseModel):
    """批量导入学生请求"""
    students: List[AddStudentRequest]

class TransferRequest(BaseModel):
    """学生调班请求"""
    studentId: int
    newClassId: int

class BanRequest(BaseModel):
    """封禁/解封学生请求"""
    studentId: int

class AddClassRequest(BaseModel):
    """新增班级请求"""
    name: str
    grade: int
    headTeacherId: Optional[int] = None

class UpdateClassRequest(BaseModel):
    """更新班级请求"""
    id: int
    name: Optional[str] = None
    grade: Optional[int] = None
    headTeacherId: Optional[int] = None

class AddExerciseTypeRequest(BaseModel):
    """新增运动项目请求"""
    name: str
    unit: str
    description: Optional[str] = None

class UpdateExerciseTypeRequest(BaseModel):
    """更新运动项目请求"""
    id: int
    name: Optional[str] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None

# ========== Dashboard接口 ==========

@router.get("/dashboard")
def get_dashboard(current_user: dict = Depends(get_current_admin)):
    """获取Dashboard统计数据"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        # 统计学生总数
        cursor.execute("SELECT COUNT(*) FROM users WHERE role='student'")
        total_students = cursor.fetchone()[0]

        # 统计活跃学生（最近7天有活动）
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        cursor.execute("""
            SELECT COUNT(DISTINCT user_id) FROM workout_records
            WHERE created_at > ?
        """, (seven_days_ago,))
        active_students = cursor.fetchone()[0]

        # 统计教师总数
        cursor.execute("SELECT COUNT(*) FROM users WHERE role='teacher'")
        total_teachers = cursor.fetchone()[0]

        # 统计班级总数
        cursor.execute("SELECT COUNT(*) FROM classes")
        total_classes = cursor.fetchone()[0]

        # 今日打卡数
        today = datetime.now().strftime("%Y-%m-%d")
        cursor.execute("""
            SELECT COUNT(*) FROM workout_records
            WHERE date(created_at) = ?
        """, (today,))
        today_checkins = cursor.fetchone()[0]

        # 近7天打卡趋势
        trend = []
        for i in range(6, -1, -1):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            cursor.execute("""
                SELECT COUNT(*) FROM workout_records
                WHERE date(created_at) = ?
            """, (date,))
            count = cursor.fetchone()[0]
            trend.append({"date": date, "count": count})

        conn.close()

        return success(data={
            "totalStudents": total_students,
            "activeStudents": active_students,
            "totalTeachers": total_teachers,
            "totalClasses": total_classes,
            "todayCheckIns": today_checkins,
            "checkInTrend": trend
        })

    except Exception as e:
        logger.error(f"获取Dashboard失败: {e}")
        return server_error(message=str(e))

# ========== 班级管理接口 ==========

@router.get("/classes")
def get_classes(current_user: dict = Depends(get_current_admin)):
    """获取班级列表 - 从数据库实时统计学生数"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 查询所有班级
        cursor.execute("SELECT * FROM classes ORDER BY grade, name")
        classes_rows = cursor.fetchall()

        # 统计每个班级的实际学生数
        cursor.execute("""
            SELECT class_name, COUNT(*) as student_count
            FROM users
            WHERE role='student'
            GROUP BY class_name
        """)
        student_counts = {}
        for row in cursor.fetchall():
            student_counts[row[0]] = row[1]

        # 查询所有教师信息
        cursor.execute("""
            SELECT t.id, t.name as teacher_name, t.user_id, u.real_name, u.username
            FROM teachers t
            LEFT JOIN users u ON t.user_id = u.user_id
        """)
        teachers_info = {}
        for row in cursor.fetchall():
            teacher_id = str(row[0])
            teacher_display_name = row[3] if row[3] else row[1]
            teachers_info[teacher_id] = {
                "name": teacher_display_name,
                "user_id": row[2]
            }

        classes = []
        for row in classes_rows:
            head_teacher_id = row['head_teacher_id']
            head_teacher_name = "未分配"
            
            if head_teacher_id:
                teacher_id_str = str(head_teacher_id)
                if teacher_id_str in teachers_info:
                    head_teacher_name = teachers_info[teacher_id_str]["name"]
                else:
                    cursor.execute("SELECT name FROM teachers WHERE id = ?", (head_teacher_id,))
                    teacher_row = cursor.fetchone()
                    if teacher_row:
                        head_teacher_name = teacher_row[0]
            
            class_item = {
                "id": row['id'],
                "name": row['name'],
                "grade": row['grade'],
                "headTeacherId": head_teacher_id,
                "studentCount": student_counts.get(row['name'], 0),
                "createdAt": row['created_at'][:10] if row['created_at'] else datetime.now().strftime("%Y-%m-%d"),
                "headTeacherName": head_teacher_name
            }
            classes.append(class_item)

        conn.close()

        return success(data={
            "total": len(classes),
            "classes": classes
        })

    except Exception as e:
        logger.error(f"获取班级列表失败: {e}")
        return server_error(message=str(e))

@router.get("/classes/{class_id}")
def get_class_detail(
    class_id: int,
    current_user: dict = Depends(get_current_admin)
):
    """获取班级详情"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 查询班级基本信息
        cursor.execute("SELECT * FROM classes WHERE id = ?", (class_id,))
        class_row = cursor.fetchone()
        
        if not class_row:
            conn.close()
            return not_found(message="班级不存在")
        
        class_data = dict(class_row)
        
        # 获取班主任信息
        head_teacher_id = class_data.get('head_teacher_id')
        if head_teacher_id:
            cursor.execute("""
                SELECT t.name, t.employee_id, t.phone, u.real_name
                FROM teachers t
                LEFT JOIN users u ON t.user_id = u.user_id
                WHERE t.id = ?
            """, (head_teacher_id,))
            teacher_row = cursor.fetchone()
            if teacher_row:
                class_data['head_teacher_name'] = teacher_row[3] or teacher_row[0]
                class_data['head_teacher_employee_id'] = teacher_row[1]
                class_data['head_teacher_phone'] = teacher_row[2]
            else:
                class_data['head_teacher_name'] = '未知'
        else:
            class_data['head_teacher_name'] = '未分配'
        
        # 统计班级学生数
        cursor.execute("""
            SELECT COUNT(*) FROM users 
            WHERE role='student' AND class_name = ?
        """, (class_data['name'],))
        student_count = cursor.fetchone()[0]
        class_data['student_count'] = student_count
        
        # 获取班级学生列表（简要信息）
        cursor.execute("""
            SELECT user_id, username, real_name, status
            FROM users
            WHERE role='student' AND class_name = ?
            ORDER BY real_name
            LIMIT 100
        """, (class_data['name'],))
        
        students = [dict(row) for row in cursor.fetchall()]
        class_data['students'] = students
        class_data['students_total'] = len(students)
        
        conn.close()
        
        return success(data=class_data)
        
    except Exception as e:
        logger.error(f"获取班级详情失败: {e}")
        return server_error(message=str(e))

@router.post("/class/add")
def add_class(request: AddClassRequest, current_user: dict = Depends(get_current_admin)):
    """新增班级"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO classes (name, grade, head_teacher_id, created_at)
            VALUES (?, ?, ?, ?)
        """, (request.name, request.grade, request.headTeacherId, datetime.now().isoformat()))
        
        class_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action="新增班级",
                target="class",
                target_id=str(class_id),
                details=f"班级名称: {request.name}, 年级: {request.grade}"
            )
        except Exception as log_e:
            logger.error(f"班级新增日志记录失败: {log_e}")
        
        return success(message="创建成功", data={
            "id": class_id, 
            "name": request.name, 
            "grade": request.grade,
            "headTeacherId": request.headTeacherId
        })
        
    except Exception as e:
        logger.error(f"新增班级失败: {e}")
        return server_error(message=str(e))

@router.post("/class/update")
def update_class(request: UpdateClassRequest, current_user: dict = Depends(get_current_admin)):
    """更新班级信息"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        # 先查询原数据
        cursor.execute("SELECT * FROM classes WHERE id = ?", (request.id,))
        old_data = cursor.fetchone()
        if not old_data:
            conn.close()
            return not_found(message="班级不存在")

        # 动态构建更新语句
        update_fields = []
        params = []
        changes = []
        
        if request.name is not None and request.name != old_data[1]:
            update_fields.append("name = ?")
            params.append(request.name)
            changes.append(f"名称: {old_data[1]} -> {request.name}")
        if request.grade is not None and request.grade != old_data[2]:
            update_fields.append("grade = ?")
            params.append(request.grade)
            changes.append(f"年级: {old_data[2]} -> {request.grade}")
        if request.headTeacherId is not None and request.headTeacherId != old_data[3]:
            update_fields.append("head_teacher_id = ?")
            params.append(request.headTeacherId)
            changes.append(f"班主任: {old_data[3]} -> {request.headTeacherId}")

        if update_fields:
            params.append(request.id)
            cursor.execute(f"""
                UPDATE classes
                SET {', '.join(update_fields)}
                WHERE id = ?
            """, params)
            conn.commit()

        # 查询更新后的数据
        cursor.execute("SELECT * FROM classes WHERE id = ?", (request.id,))
        row = cursor.fetchone()
        updated = {
            "id": row[0],
            "name": row[1],
            "grade": row[2],
            "headTeacherId": row[3],
            "createdAt": row[4][:10] if row[4] else None
        }
        conn.close()
        
        # 记录审计日志
        if changes:
            try:
                admin_name = current_user.get("name", "管理员")
                audit_logger.log_admin_action(
                    admin_name=admin_name,
                    action="更新班级",
                    target="class",
                    target_id=str(request.id),
                    details="; ".join(changes)
                )
            except Exception as log_e:
                logger.error(f"班级更新日志记录失败: {log_e}")

        return success(message="更新成功", data=updated)

    except Exception as e:
        logger.error(f"更新班级失败: {e}")
        return server_error(message=str(e))

@router.get("/classes/{class_id}/students")
def get_class_students(class_id: int, current_user: dict = Depends(get_current_admin)):
    """获取指定班级的学生列表"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 获取班级名称
        cursor.execute("SELECT name FROM classes WHERE id = ?", (class_id,))
        class_row = cursor.fetchone()
        if not class_row:
            conn.close()
            return not_found(message="班级不存在")

        class_name = class_row[0]

        # 查询该班级的学生
        cursor.execute("""
            SELECT user_id as id, username as studentId, real_name as name, class_name as className
            FROM users
            WHERE role='student' AND class_name = ?
            ORDER BY real_name
        """, (class_name,))

        students = [dict(row) for row in cursor.fetchall()]
        conn.close()

        return success(data={
            "class_id": class_id,
            "total": len(students),
            "students": students
        })

    except Exception as e:
        logger.error(f"获取班级学生失败: {e}")
        return server_error(message=str(e))

# ========== 教师管理接口 ==========

@router.get("/teachers")
def get_teachers(current_user: dict = Depends(get_current_admin)):
    """获取教师列表 - 包含所有教师"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 查询所有教师，关联 users 表获取真实姓名
        cursor.execute("""
            SELECT t.*, u.real_name as user_real_name, u.username
            FROM teachers t
            LEFT JOIN users u ON t.user_id = u.user_id
            ORDER BY t.created_at DESC
        """)
        teachers_rows = cursor.fetchall()

        # 查询教师负责的班级
        cursor.execute("""
            SELECT tc.teacher_id, c.id, c.name
            FROM teacher_classes tc
            JOIN classes c ON tc.class_id = c.id
        """)
        teacher_classes = {}
        for row in cursor.fetchall():
            teacher_id = row[0]
            if teacher_id not in teacher_classes:
                teacher_classes[teacher_id] = []
            teacher_classes[teacher_id].append({
                "id": row[1],
                "name": row[2]
            })

        teachers = []
        for row in teachers_rows:
            teacher = dict(row)
            teacher_id = teacher['id']

            # 使用 real_name 优先，如果没有则用 name
            teacher_name = teacher.get('user_real_name') or teacher.get('name')

            # 构建教师对象
            teacher_item = {
                "id": teacher_id,
                "name": teacher_name,
                "employeeId": teacher.get('employee_id'),
                "phone": teacher.get('phone'),
                "status": teacher.get('status'),
                "userId": teacher.get('user_id'),
                "classIds": [c['id'] for c in teacher_classes.get(teacher_id, [])],
                "classNames": ', '.join([c['name'] for c in teacher_classes.get(teacher_id, [])]),
                "createdAt": teacher.get('created_at')[:10] if teacher.get('created_at') else datetime.now().strftime("%Y-%m-%d")
            }
            teachers.append(teacher_item)

        conn.close()

        return success(data=teachers)

    except Exception as e:
        logger.error(f"获取教师列表失败: {e}")
        return server_error(message=str(e))

@router.post("/teacher/add")
def add_teacher(request: AddTeacherRequest, current_user: dict = Depends(get_current_admin)):
    """新增教师"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        # 生成用户ID
        user_id = f"teacher_{int(datetime.now().timestamp())}"

        # 插入 users 表
        password_hash = hashlib.sha256('123456'.encode()).hexdigest()
        cursor.execute("""
            INSERT INTO users (user_id, username, password_hash, role, real_name, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, request.employeeId, password_hash, 'teacher', request.name, datetime.now().isoformat()))

        # 插入 teachers 表
        cursor.execute("""
            INSERT INTO teachers (name, employee_id, phone, status, created_at, user_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (request.name, request.employeeId, request.phone, 'active', datetime.now().isoformat(), user_id))

        teacher_id = cursor.lastrowid

        # 插入教师-班级关联
        for class_id in request.classIds:
            cursor.execute("""
                INSERT INTO teacher_classes (teacher_id, class_id)
                VALUES (?, ?)
            """, (teacher_id, class_id))

        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action="新增教师",
                target="teacher",
                target_id=str(teacher_id),
                details=f"教师姓名: {request.name}, 工号: {request.employeeId}, 电话: {request.phone}"
            )
        except Exception as log_e:
            logger.error(f"教师新增日志记录失败: {log_e}")

        return success(message="添加成功", data={"id": teacher_id, "user_id": user_id, **request.dict()})

    except Exception as e:
        logger.error(f"新增教师失败: {e}")
        return server_error(message=str(e))

@router.post("/teacher/update")
def update_teacher(request: UpdateTeacherRequest, current_user: dict = Depends(get_current_admin)):
    """更新教师信息"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 查询原数据
        cursor.execute("SELECT * FROM teachers WHERE id = ?", (request.id,))
        old_teacher = cursor.fetchone()
        if not old_teacher:
            conn.close()
            return not_found(message="教师不存在")
        
        # 动态构建更新语句
        update_fields = []
        params = []
        changes = []
        
        if request.name is not None and request.name != old_teacher[1]:
            update_fields.append("name = ?")
            params.append(request.name)
            changes.append(f"姓名: {old_teacher[1]} -> {request.name}")
        if request.employeeId is not None and request.employeeId != old_teacher[2]:
            update_fields.append("employee_id = ?")
            params.append(request.employeeId)
            changes.append(f"工号: {old_teacher[2]} -> {request.employeeId}")
        if request.phone is not None and request.phone != old_teacher[3]:
            update_fields.append("phone = ?")
            params.append(request.phone)
            changes.append(f"电话: {old_teacher[3]} -> {request.phone}")
        if request.status is not None and request.status != old_teacher[4]:
            update_fields.append("status = ?")
            params.append(request.status)
            changes.append(f"状态: {old_teacher[4]} -> {request.status}")
        
        if update_fields:
            params.append(request.id)
            cursor.execute(f"""
                UPDATE teachers 
                SET {', '.join(update_fields)}
                WHERE id = ?
            """, params)
            conn.commit()
        
        # 同时更新 users 表中的 real_name（如果提供了name）
        if request.name and old_teacher[6]:
            cursor.execute("""
                UPDATE users SET real_name = ? WHERE user_id = ?
            """, (request.name, old_teacher[6]))
            conn.commit()
        
        conn.close()
        
        # 记录审计日志
        if changes:
            try:
                admin_name = current_user.get("name", "管理员")
                audit_logger.log_admin_action(
                    admin_name=admin_name,
                    action="更新教师",
                    target="teacher",
                    target_id=str(request.id),
                    details="; ".join(changes)
                )
            except Exception as log_e:
                logger.error(f"教师更新日志记录失败: {log_e}")
        
        return success(message="更新成功")
        
    except Exception as e:
        logger.error(f"更新教师失败: {e}")
        return server_error(message=str(e))

@router.post("/teacher/reset-password")
def reset_teacher_password(request: ResetPasswordRequest, current_user: dict = Depends(get_current_admin)):
    """重置教师密码为 123456"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        # 查询教师信息
        cursor.execute("SELECT user_id, name FROM teachers WHERE id = ?", (request.id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return not_found(message="教师不存在")

        user_id = row[0]
        teacher_name = row[1]

        # 重置密码
        password_hash = hashlib.sha256('123456'.encode()).hexdigest()
        cursor.execute("""
            UPDATE users SET password_hash = ? WHERE user_id = ?
        """, (password_hash, user_id))

        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action="重置密码",
                target="teacher",
                target_id=str(request.id),
                details=f"教师: {teacher_name}"
            )
        except Exception as log_e:
            logger.error(f"教师密码重置日志记录失败: {log_e}")

        return success(message="密码已重置为 123456")

    except Exception as e:
        logger.error(f"重置密码失败: {e}")
        return server_error(message=str(e))

# ========== 学生管理接口 ==========

@router.get("/students")
def get_students(current_user: dict = Depends(get_current_admin)):
    """获取学生列表 - 包含完整字段和classId"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 确保必要列存在
        cursor.execute("PRAGMA table_info(users)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'parent_name' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN parent_name TEXT")
        if 'parent_phone' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN parent_phone TEXT")
        if 'status' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN status TEXT DEFAULT 'active'")
        if 'last_active' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN last_active TIMESTAMP")
        
        # 获取班级ID映射
        cursor.execute("SELECT id, TRIM(name) as name FROM classes")
        class_map = {}
        for row in cursor.fetchall():
            class_map[row[1]] = row[0]
        
        cursor.execute("""
            SELECT 
                u.user_id as id, 
                u.username as studentId, 
                u.real_name as name,
                TRIM(u.class_name) as className,
                u.parent_name as parentName,
                u.parent_phone as parentPhone,
                u.status,
                u.last_active as lastActive
            FROM users u
            WHERE u.role='student'
            ORDER BY u.real_name
        """)
        
        students = []
        for row in cursor.fetchall():
            student = dict(row)
            # 设置 classId
            class_name = student.get('className')
            student['classId'] = class_map.get(class_name) if class_name else None
            
            # 确保字段不为空
            if not student.get('parentName'):
                student['parentName'] = f"{student.get('name', '学生')}家长"
            if not student.get('parentPhone'):
                student['parentPhone'] = ""
            if not student.get('status'):
                student['status'] = "active"
                
            students.append(student)
        
        conn.close()
        return success(data=students)
        
    except Exception as e:
        logger.error(f"获取学生列表失败: {e}")
        return server_error(message=str(e))

@router.post("/student/add")
def add_student(request: AddStudentRequest, current_user: dict = Depends(get_current_admin)):
    """新增学生"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        # 获取班级名称
        cursor.execute("SELECT name FROM classes WHERE id = ?", (request.classId,))
        class_row = cursor.fetchone()
        class_name = class_row[0] if class_row else f"班级{request.classId}"

        # 插入 users 表
        password_hash = hashlib.sha256('123456'.encode()).hexdigest()
        cursor.execute("""
            INSERT INTO users (user_id, username, password_hash, role, real_name, class_name, parent_name, parent_phone, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            request.studentId, 
            request.studentId, 
            password_hash, 
            'student', 
            request.name, 
            class_name,
            request.parentName or f"{request.name}家长",
            request.parentPhone or "",
            datetime.now().isoformat()
        ))

        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action="新增学生",
                target="student",
                target_id=request.studentId,
                details=f"学生姓名: {request.name}, 班级: {class_name}, 家长: {request.parentName or request.name}"
            )
        except Exception as log_e:
            logger.error(f"学生新增日志记录失败: {log_e}")

        return success(message="添加成功", data={
            "id": request.studentId,
            "name": request.name,
            "classId": request.classId,
            "className": class_name,
            "parentName": request.parentName or f"{request.name}家长",
            "parentPhone": request.parentPhone or ""
        })

    except Exception as e:
        logger.error(f"新增学生失败: {e}")
        return server_error(message=str(e))

@router.post("/student/import")
def import_students(request: BatchStudentRequest, current_user: dict = Depends(get_current_admin)):
    """批量导入学生"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        imported = 0
        errors = []
        student_names = []

        for student in request.students:
            try:
                # 获取班级名称
                cursor.execute("SELECT name FROM classes WHERE id = ?", (student.classId,))
                class_row = cursor.fetchone()
                class_name = class_row[0] if class_row else f"班级{student.classId}"

                # 插入 users 表
                password_hash = hashlib.sha256('123456'.encode()).hexdigest()
                cursor.execute("""
                    INSERT INTO users (user_id, username, password_hash, role, real_name, class_name, parent_name, parent_phone, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    student.studentId, 
                    student.studentId, 
                    password_hash, 
                    'student', 
                    student.name, 
                    class_name,
                    student.parentName or f"{student.name}家长",
                    student.parentPhone or "",
                    datetime.now().isoformat()
                ))

                imported += 1
                student_names.append(student.name)
            except Exception as e:
                errors.append(f"{student.studentId}: {str(e)}")

        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action="批量导入学生",
                target="student",
                target_id="batch",
                details=f"成功导入{imported}名学生"
            )
        except Exception as log_e:
            logger.error(f"批量导入学生日志记录失败: {log_e}")

        message = f"成功导入{imported}名学生"
        if errors:
            message += f"，{len(errors)}条失败"

        return success(message=message)

    except Exception as e:
        logger.error(f"批量导入失败: {e}")
        return server_error(message=str(e))

@router.post("/student/transfer")
def student_transfer(request: TransferRequest, current_user: dict = Depends(get_current_admin)):
    """学生调班"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        # 查询学生原班级
        cursor.execute("SELECT class_name, real_name FROM users WHERE user_id = ? AND role='student'", (str(request.studentId),))
        student = cursor.fetchone()
        if not student:
            conn.close()
            return not_found(message="学生不存在")
        
        old_class_name = student[0]
        student_name = student[1]

        # 获取新班级名称和ID
        cursor.execute("SELECT id, name FROM classes WHERE id = ?", (request.newClassId,))
        class_row = cursor.fetchone()
        if not class_row:
            conn.close()
            return not_found(message="目标班级不存在")

        new_class_id = class_row[0]
        new_class_name = class_row[1]

        # 更新学生班级
        cursor.execute("""
            UPDATE users SET class_name = ? WHERE user_id = ?
        """, (new_class_name, str(request.studentId)))

        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action="学生调班",
                target="student",
                target_id=str(request.studentId),
                details=f"学生: {student_name}, 从 {old_class_name} 调至 {new_class_name}"
            )
        except Exception as log_e:
            logger.error(f"学生调班日志记录失败: {log_e}")

        return success(message="调班成功", data={
            "studentId": request.studentId,
            "newClassId": new_class_id,
            "newClassName": new_class_name
        })

    except Exception as e:
        logger.error(f"学生调班失败: {e}")
        return server_error(message=str(e))

@router.post("/student/toggle-ban")
def toggle_ban(request: BanRequest, current_user: dict = Depends(get_current_admin)):
    """封禁/解封学生"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 确保 status 列存在
        cursor.execute("PRAGMA table_info(users)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'status' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN status TEXT DEFAULT 'active'")
            conn.commit()

        # 查询学生信息
        cursor.execute("SELECT status, real_name FROM users WHERE user_id = ? AND role='student'", (str(request.studentId),))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return not_found(message="学生不存在")
        
        current_status = row[0] if row[0] else 'active'
        student_name = row[1]
        new_status = 'banned' if current_status == 'active' else 'active'
        
        cursor.execute("""
            UPDATE users SET status = ? WHERE user_id = ?
        """, (new_status, str(request.studentId)))
        
        conn.commit()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            action_msg = "封禁" if new_status == 'banned' else "解封"
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action=action_msg,
                target="student",
                target_id=str(request.studentId),
                details=f"学生: {student_name}, 状态: {new_status}"
            )
        except Exception as log_e:
            logger.error(f"学生封禁/解封日志记录失败: {log_e}")
        
        return success(message=f"{'封禁' if new_status=='banned' else '解封'}账号成功", data={"status": new_status})
        
    except Exception as e:
        logger.error(f"切换状态失败: {e}")
        return server_error(message=str(e))

# ========== 运动项目管理接口 ==========

@router.get("/exercise-types")
def get_exercise_types(current_user: dict = Depends(get_current_admin)):
    """获取运动项目列表"""
    try:
        conn = sqlite3.connect('puppy.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM exercise_types ORDER BY name")
        types = [dict(row) for row in cursor.fetchall()]
        conn.close()

        return success(data=types)

    except Exception as e:
        logger.error(f"获取运动项目失败: {e}")
        return server_error(message=str(e))

@router.post("/exercise-type/add")
def add_exercise_type(request: AddExerciseTypeRequest, current_user: dict = Depends(get_current_admin)):
    """新增运动项目"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        # 确保表存在
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS exercise_types (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                unit TEXT,
                description TEXT,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP
            )
        """)
        
        # 检查是否已存在同名项目
        cursor.execute("SELECT id FROM exercise_types WHERE name = ?", (request.name,))
        existing = cursor.fetchone()
        if existing:
            conn.close()
            return success(message="项目已存在", data={"id": existing[0]})
        
        cursor.execute("""
            INSERT INTO exercise_types (name, unit, description, status, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (request.name, request.unit, request.description or '', 'active', datetime.now().isoformat()))
        
        type_id = cursor.lastrowid
        conn.commit()
        
        # 查询返回
        cursor.execute("SELECT * FROM exercise_types WHERE id = ?", (type_id,))
        row = cursor.fetchone()
        conn.close()
        
        # 记录审计日志
        try:
            admin_name = current_user.get("name", "管理员")
            audit_logger.log_admin_action(
                admin_name=admin_name,
                action="新增运动项目",
                target="exercise",
                target_id=str(type_id),
                details=f"项目名称: {request.name}, 单位: {request.unit}"
            )
        except Exception as log_e:
            logger.error(f"运动项目新增日志记录失败: {log_e}")
        
        if row:
            return success(message="添加成功", data={
                "id": row[0],
                "name": row[1],
                "unit": row[2],
                "description": row[3],
                "status": row[4]
            })
        return success(message="添加成功", data={"id": type_id})
        
    except Exception as e:
        logger.error(f"新增运动项目失败: {e}")
        return server_error(message=str(e))

@router.post("/exercise-type/update")
def update_exercise_type(request: UpdateExerciseTypeRequest, current_user: dict = Depends(get_current_admin)):
    """更新运动项目"""
    try:
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()

        # 查询原数据
        cursor.execute("SELECT * FROM exercise_types WHERE id = ?", (request.id,))
        old_data = cursor.fetchone()
        if not old_data:
            conn.close()
            return not_found(message="项目不存在")

        # 动态构建更新语句
        update_fields = []
        params = []
        changes = []
        
        if request.name is not None and request.name != old_data[1]:
            update_fields.append("name = ?")
            params.append(request.name)
            changes.append(f"名称: {old_data[1]} -> {request.name}")
        if request.unit is not None and request.unit != old_data[2]:
            update_fields.append("unit = ?")
            params.append(request.unit)
            changes.append(f"单位: {old_data[2]} -> {request.unit}")
        if request.description is not None and request.description != old_data[3]:
            update_fields.append("description = ?")
            params.append(request.description)
            changes.append(f"描述: {old_data[3]} -> {request.description}")
        if request.status is not None and request.status != old_data[4]:
            update_fields.append("status = ?")
            params.append(request.status)
            changes.append(f"状态: {old_data[4]} -> {request.status}")

        if update_fields:
            params.append(request.id)
            cursor.execute(f"""
                UPDATE exercise_types
                SET {', '.join(update_fields)}
                WHERE id = ?
            """, params)
            conn.commit()

        # 查询更新后的数据
        cursor.execute("SELECT * FROM exercise_types WHERE id = ?", (request.id,))
        row = cursor.fetchone()
        updated = {
            "id": row[0],
            "name": row[1],
            "unit": row[2],
            "description": row[3],
            "status": row[4]
        }
        conn.close()
        
        # 记录审计日志
        if changes:
            try:
                admin_name = current_user.get("name", "管理员")
                audit_logger.log_admin_action(
                    admin_name=admin_name,
                    action="更新运动项目",
                    target="exercise",
                    target_id=str(request.id),
                    details="; ".join(changes)
                )
            except Exception as log_e:
                logger.error(f"运动项目更新日志记录失败: {log_e}")

        return success(message="更新成功", data=updated)

    except Exception as e:
        logger.error(f"更新运动项目失败: {e}")
        return server_error(message=str(e))

# ========== 系统日志接口 ==========

@router.get("/logs")
def get_logs(current_user: dict = Depends(get_current_admin)):
    """获取系统操作日志 - 适配现有表结构"""
    try:
        import sqlite3
        conn = sqlite3.connect('audit_logs.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 根据实际表结构查询
        cursor.execute("""
            SELECT 
                id,
                operator_name,
                action_type,
                target_type,
                target_id,
                reason,
                created_at
            FROM audit_logs 
            ORDER BY created_at DESC 
            LIMIT 100
        """)
        
        rows = cursor.fetchall()
        logs = []
        for row in rows:
            log_entry = {
                "id": row[0],
                "operator": row[1] or "未知",
                "action": row[2] or "未知操作",
                "target_type": row[3] or "未知",
                "target": row[4] or "",
                "detail": row[5] or "",
                "createdAt": row[6] or ""
            }
            logs.append(log_entry)
        
        print(f"DEBUG - 找到 {len(logs)} 条日志")
        conn.close()
        return success(data=logs)
        
    except Exception as e:
        print(f"日志错误: {e}")
        return success(data=[])
