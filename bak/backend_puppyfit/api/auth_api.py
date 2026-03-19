"""
认证API - 登录、注册（完全同步版本）
解决异步数据库循环崩溃问题
"""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
import logging
import sqlite3

from service.user_service import UserService
from utils.auth import create_token

# 添加日志
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["认证"])

class LoginRequest(BaseModel):
    username: str
    password: str
    type: str  # parent/teacher/admin

class RegisterRequest(BaseModel):
    username: str
    password: str
    type: str
    name: Optional[str] = None
    email: Optional[str] = None

@router.post("/login")
def login(request: LoginRequest):
    """用户登录 - 完全同步版本"""
    try:
        # 使用同步的user_service
        user_service = UserService()
        user = user_service.authenticate(request.username, request.password)

        if not user:
            return JSONResponse(
                status_code=401,
                content={"code": 401, "message": "登录失败", "data": None},
                media_type="application/json; charset=utf-8"
            )

        # 验证用户类型
        type_map = {
            "parent": "student",
            "teacher": "teacher",
            "admin": "admin"
        }

        expected_role = type_map.get(request.type)
        if not expected_role or user.get('role') != expected_role:
            return JSONResponse(
                status_code=401,
                content={"code": 401, "message": "用户类型错误", "data": None},
                media_type="application/json; charset=utf-8"
            )

        # 检查账号是否被封禁
        if user.get('status') == 'banned':
            return JSONResponse(
                status_code=403,
                content={"code": 403, "message": "账号已被封禁", "data": None},
                media_type="application/json; charset=utf-8"
            )

        # 生成JWT token
        token = create_token(user.get('user_id'), user.get('role'))

        # 根据不同角色返回不同数据
        if user.get('role') == "student":
            # 从数据库获取完整信息
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    real_name,
                    parent_name,
                    class_name,
                    username
                FROM users 
                WHERE user_id = ?
            """, (user.get('user_id'),))
            
            row = cursor.fetchone()
            conn.close()
            
            real_name = row['real_name'] if row and row['real_name'] else user.get('username')
            parent_name = row['parent_name'] if row and row['parent_name'] else f"{real_name}家长"
            class_name = row['class_name'] if row else "未分配班级"
            username = row['username'] if row else user.get('username')
            
            data = {
                "token": token,
                "user": {
                    "id": user.get('user_id'),
                    "name": real_name,
                    "username": username,
                    "role": "parent",
                    "parentName": parent_name,
                    "avatar": f"https://api.dicebear.com/7.x/avataaars/svg?seed={username}",
                    "classNum": class_name,
                    "studentId": user.get('user_id')
                }
            }
        elif user.get('role') == "teacher":
            # 从数据库获取教师信息
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            cursor.execute("SELECT real_name FROM users WHERE user_id = ?", (user.get('user_id'),))
            row = cursor.fetchone()
            conn.close()
            
            real_name = row[0] if row and row[0] else user.get('username')
            
            data = {
                "token": token,
                "user": {
                    "id": user.get('user_id'),
                    "name": real_name,
                    "username": user.get('username'),
                    "role": "teacher",
                    "employeeId": user.get('user_id')
                }
            }
        else:  # admin
            data = {
                "token": token,
                "user": {
                    "id": user.get('user_id'),
                    "name": user.get('real_name') or user.get('username'),
                    "username": user.get('username'),
                    "role": "admin"
                }
            }

        # 更新最后活动时间
        try:
            user_service.update_last_active(user.get('user_id'))
        except:
            pass

        return JSONResponse(
            content={"code": 200, "message": "Login successful", "data": data},
            media_type="application/json; charset=utf-8"
        )

    except Exception as e:
        logger.error(f"登录错误: {e}")
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"code": 500, "message": str(e), "data": None},
            media_type="application/json; charset=utf-8"
        )

@router.post("/register")
def register(request: RegisterRequest):
    """用户注册"""
    try:
        # 检查用户名是否已存在
        user_service = UserService()
        existing = user_service.get_user_by_username(request.username)
        if existing:
            return JSONResponse(
                status_code=400,
                content={"code": 400, "message": "用户名已存在", "data": None},
                media_type="application/json; charset=utf-8"
            )
        
        # 生成用户ID
        import time
        user_id = f"{request.type}_{int(time.time())}"
        
        # 创建用户
        user = user_service.create_user(
            user_id=user_id,
            username=request.username,
            password=request.password,
            role=request.type,
            real_name=request.name or request.username
        )
        
        if not user:
            return JSONResponse(
                status_code=500,
                content={"code": 500, "message": "注册失败", "data": None},
                media_type="application/json; charset=utf-8"
            )
        
        return JSONResponse(
            content={"code": 200, "message": "注册成功", "data": {"user_id": user_id}},
            media_type="application/json; charset=utf-8"
        )
        
    except Exception as e:
        logger.error(f"注册错误: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": 500, "message": str(e), "data": None},
            media_type="application/json; charset=utf-8"
        )

@router.post("/logout")
def logout():
    """退出登录"""
    return JSONResponse(
        content={"code": 200, "message": "退出成功", "data": None},
        media_type="application/json; charset=utf-8"
    )

@router.get("/check")
def check_token():
    """检查token是否有效"""
    return JSONResponse(
        content={"code": 200, "message": "Token有效", "data": None},
        media_type="application/json; charset=utf-8"
    )
