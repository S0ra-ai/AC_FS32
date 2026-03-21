'''
:brief 认证路由
:desc 提供注册、登录、令牌刷新及当前用户信息接口。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import create_access_token, get_current_user, verify_token
from backend.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserInfo
from backend.config import settings
from backend.database.models import User
from backend.database.session import get_db
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _build_token_response(user: User) -> TokenResponse:
    '''
    :brief 为指定用户生成令牌响应
    :param user: User ORM 对象
    :return TokenResponse
    '''
    token = create_access_token({
        "sub": user.id,
        "username": user.username,
        "role": user.role,
    })
    return TokenResponse(
        access_token=token,
        expires_in=settings.JWT_EXPIRE_MINUTES * 60,
    )


def _login_response_data(user: User, token_resp: TokenResponse) -> dict:
    '''
    :brief 构建登录/注册成功的响应 data
    :desc 包含 token（前端直接读取）和 user 信息。
    :param user: User ORM 对象
    :param token_resp: 令牌响应
    :return dict
    '''
    return {
        "token": token_resp.access_token,
        "access_token": token_resp.access_token,
        "token_type": token_resp.token_type,
        "expires_in": token_resp.expires_in,
        "user": {
            "id": user.id,
            "username": user.username,
            "role": user.role,
        },
    }


@router.post("/register", response_model=ApiResponse)
async def register(req: RegisterRequest, db: Session = Depends(get_db)):
    '''
    :brief 用户注册
    :param req: 注册请求体
    :param db: 数据库会话
    :return 包含令牌的统一响应
    '''
    existing = db.query(User).filter(User.username == req.username).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户名已存在",
        )

    user = User(
        username=req.username,
        password_hash=_pwd_context.hash(req.password),
        role="viewer",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    logger.info("[Auth] 用户注册成功: %s (role=%s)", user.username, user.role)
    token_resp = _build_token_response(user)
    return ApiResponse(success=True, message="注册成功", data=_login_response_data(user, token_resp))


@router.post("/login", response_model=ApiResponse)
async def login(req: LoginRequest, db: Session = Depends(get_db)):
    '''
    :brief 用户登录
    :param req: 登录请求体
    :param db: 数据库会话
    :return 包含令牌的统一响应
    '''
    user = db.query(User).filter(User.username == req.username).first()
    if user is None or not _pwd_context.verify(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账户已被禁用",
        )

    logger.info("[Auth] 用户登录: %s", user.username)
    token_resp = _build_token_response(user)
    return ApiResponse(success=True, message="登录成功", data=_login_response_data(user, token_resp))


@router.post("/refresh", response_model=ApiResponse)
async def refresh_token(current_user: User = Depends(get_current_user)):
    '''
    :brief 刷新令牌
    :param current_user: 当前已认证用户
    :return 包含新令牌的统一响应
    '''
    token_resp = _build_token_response(current_user)
    return ApiResponse(success=True, message="令牌已刷新", data=_login_response_data(current_user, token_resp))


@router.get("/me", response_model=ApiResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    '''
    :brief 获取当前用户信息
    :param current_user: 当前已认证用户
    :return 用户信息
    '''
    user_info = UserInfo.model_validate(current_user)
    return ApiResponse(success=True, data=user_info.model_dump(mode="json"))
