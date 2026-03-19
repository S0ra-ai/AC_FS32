'''
:brief 公共响应模型
:desc 定义 API 统一响应格式和分页响应格式，供所有路由模块复用。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from typing import Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResponse(BaseModel):
    '''
    :brief 统一 API 响应体
    '''
    success: bool = True
    message: str = ""
    data: Optional[Any] = None


class PaginatedResponse(BaseModel, Generic[T]):
    '''
    :brief 分页响应体
    '''
    items: List[T] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20
