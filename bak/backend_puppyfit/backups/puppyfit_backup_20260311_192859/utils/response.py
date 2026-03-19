"""
统一响应格式工具 - 强制UTF-8编码
错误码说明：
200 成功
401 未授权/登录失败
403 权限不足
404 资源不存在
500 服务器错误
"""
from fastapi.responses import JSONResponse
from typing import Optional, Any

def success(data: Any = None, message: str = "Success", code: int = 200):
    """成功响应 (200) - 强制UTF-8"""
    return JSONResponse(
        status_code=200,
        content={
            "code": code,
            "message": message,
            "data": data
        },
        media_type="application/json; charset=utf-8"
    )

def unauthorized(message: str = "未授权", data: Any = None):
    """401 未授权/登录失败"""
    return JSONResponse(
        status_code=401,
        content={
            "code": 401,
            "message": message,
            "data": data
        },
        media_type="application/json; charset=utf-8"
    )

def forbidden(message: str = "权限不足", data: Any = None):
    """403 权限不足"""
    return JSONResponse(
        status_code=403,
        content={
            "code": 403,
            "message": message,
            "data": data
        },
        media_type="application/json; charset=utf-8"
    )

def not_found(message: str = "资源不存在", data: Any = None):
    """404 资源不存在"""
    return JSONResponse(
        status_code=404,
        content={
            "code": 404,
            "message": message,
            "data": data
        },
        media_type="application/json; charset=utf-8"
    )

def server_error(message: str = "服务器错误", data: Any = None):
    """500 服务器错误"""
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": message,
            "data": data
        },
        media_type="application/json; charset=utf-8"
    )
