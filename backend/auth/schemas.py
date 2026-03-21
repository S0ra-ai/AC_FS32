'''
:brief 认证模块 Pydantic 数据模型
:desc 定义登录、注册、令牌响应及用户信息等请求/响应模型。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    '''
    :brief 登录请求体
    '''
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1)


class RegisterRequest(BaseModel):
    '''
    :brief 注册请求体
    '''
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6)
    role: str = Field(default="operator", pattern=r"^(admin|operator|viewer|teacher)$")


class TokenResponse(BaseModel):
    '''
    :brief 令牌响应体
    '''
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserInfo(BaseModel):
    '''
    :brief 用户信息响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    role: str
    created_at: datetime
