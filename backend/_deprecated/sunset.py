'''
:brief 已弃用路由占位（fitness / teacher）
:desc 智巡 ZhiXun 自 v1.35 起移除健身/教师领域。原 /api/fitness/* 与 /api/teacher/*
      路由保留 30 天占位，统一返回 410 Gone，并通过 Sunset/Deprecation 响应头通知调用方。
      源代码已归档至 bak/backend-fitness-v1.34/ 与 bak/backend-teacher-v1.34/。

:author AC_FS32
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief BE-01 归档 fitness/teacher 模块，新增 410 Gone 占位
'''

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

# Sunset 时间（30 天后停止提供占位响应）— RFC 8594 HTTP Date
SUNSET_DATE = "Wed, 27 May 2026 00:00:00 GMT"
SUNSET_ISO = "2026-05-27"


def _gone_response(domain: str, request: Request) -> JSONResponse:
    return JSONResponse(
        status_code=410,
        headers={
            "Sunset": SUNSET_DATE,
            "Deprecation": "true",
            "Link": '</doc/PRODUCT_OVERVIEW.md>; rel="deprecation"',
        },
        content={
            "code": 410,
            "message": f"{domain} 接口已移除（v1.35），将于 {SUNSET_ISO} 完全下线。",
            "detail": {
                "domain": domain,
                "sunset": SUNSET_ISO,
                "archive": f"bak/backend-{domain}-v1.34/",
                "reason": "智巡 ZhiXun 产品定位调整为机器人小车，不再提供健身/教师场景。",
            },
            "path": str(request.url.path),
        },
    )


fitness_router = APIRouter()
teacher_router = APIRouter()


@fitness_router.api_route(
    "/{full_path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    include_in_schema=False,
)
async def fitness_gone(full_path: str, request: Request) -> JSONResponse:
    return _gone_response("fitness", request)


@teacher_router.api_route(
    "/{full_path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    include_in_schema=False,
)
async def teacher_gone(full_path: str, request: Request) -> JSONResponse:
    return _gone_response("teacher", request)
