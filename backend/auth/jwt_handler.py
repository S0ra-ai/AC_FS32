'''
:brief JWT 令牌处理
:desc 提供令牌创建、验证及 FastAPI 依赖注入（get_current_user）。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.models import User
from backend.database.session import get_db

_security = HTTPBearer(auto_error=False)


def create_access_token(data: dict) -> str:
    '''
    :brief 创建 JWT 访问令牌
    :param data: 载荷字典，通常包含 {"sub": user_id, "username": ...}
    :return 编码后的 JWT 字符串
    '''
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    to_encode["exp"] = expire
    to_encode["iat"] = datetime.now(timezone.utc)
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def verify_token(token: str) -> dict:
    '''
    :brief 验证并解码 JWT 令牌
    :param token: JWT 字符串
    :return 解码后的载荷字典
    :raises HTTPException: 令牌过期或无效时返回 401
    '''
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌已过期",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效令牌",
        )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_security),
    db: Session = Depends(get_db),
) -> User:
    '''
    :brief FastAPI 依赖：从 Authorization 头提取并验证当前用户
    :param credentials: HTTP Bearer 凭证
    :param db: 数据库会话
    :return 当前已认证的 User ORM 对象
    :raises HTTPException: 未提供凭证、令牌无效或用户不存在时返回 401
    '''
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供认证凭证",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_token(credentials.credentials)
    user_id: str | None = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌载荷无效",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已禁用",
        )

    return user
