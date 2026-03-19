"""
认证API - 登录、注册
"""
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
import logging
import sqlite3

from data_model.database import get_db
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
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """用户登录 - 修复封禁校验和乱码问题"""
    try:
        user_service = UserService(db)
        user = await user_service.authenticate(request.username, request.password)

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
        if not expected_role or user.role != expected_role:
            return JSONResponse(
                status_code=401,
                content={"code": 401, "message": "用户类型错误", "data": None},
                media_type="application/json; charset=utf-8"
            )

        # 检查账号是否被封禁 - 直接从数据库查询
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            cursor.execute("SELECT status FROM users WHERE user_id = ?", (user.user_id,))
            status_row = cursor.fetchone()
            conn.close()

            if status_row and status_row[0] == 'banned':
                return JSONResponse(
                    status_code=403,
                    content={"code": 403, "message": "账号已被封禁", "data": None},
                    media_type="application/json; charset=utf-8"
                )
        except Exception as e:
            logger.error(f"查询用户状态失败: {e}")
            # 如果查询失败，继续登录流程

        # 生成JWT token
        token = create_token(user.user_id, user.role)

        # 根据不同角色返回不同数据
        if user.role == "student":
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
            """, (user.user_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            real_name = row['real_name'] if row and row['real_name'] else user.username
            parent_name = row['parent_name'] if row and row['parent_name'] else f"{real_name}家长"
            class_name = row['class_name'] if row else "未分配班级"
            username = row['username'] if row else user.username
            
            data = {
                "token": token,
                "user": {
                    "id": user.user_id,
                    "name": real_name,
                    "username": username,
                    "role": "parent",
                    "parentName": parent_name,
                    "avatar": f"https://api.dicebear.com/7.x/avataaars/svg?seed={username}",
                    "classNum": class_name,
                    "studentId": user.user_id
                }
            }
        elif user.role == "teacher":
            # 从数据库获取教师信息
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            cursor.execute("SELECT real_name FROM users WHERE user_id = ?", (user.user_id,))
            row = cursor.fetchone()
            conn.close()
            
            real_name = row[0] if row and row[0] else user.username
            
            data = {
                "token": token,
                "user": {
                    "id": user.user_id,
                    "name": real_name,
                    "username": user.username,
                    "role": "teacher",
                    "employeeId": user.user_id
                }
            }
        else:  # admin
            data = {
                "token": token,
                "user": {
                    "id": user.user_id,
                    "name": user.real_name or user.username,
                    "username": user.username,
                    "role": "admin"
                }
            }

        return JSONResponse(
            content={"code": 200, "message": "Login successful", "data": data},
            media_type="application/json; charset=utf-8"
        )

    except Exception as e:
        logger.error(f"登录错误: {e}")
        return JSONResponse(
            status_code=500,
            content={"code": 500, "message": str(e), "data": None},
            media_type="application/json; charset=utf-8"
        )

@router.post("/register")
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """用户注册（待实现）"""
    return JSONResponse(
        content={"code": 200, "message": "注册功能开发中", "data": None},
        media_type="application/json; charset=utf-8"
    )
