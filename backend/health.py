'''
:brief 顶层健康检查端点（/health, /ready）
:desc 供 RES-04 systemd healthcheck.sh 与外部探针使用。与现有 /api/health 并存，
      无需鉴权、无前缀，返回精简 JSON。

:author AC_FS32
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief BE-02 新增 /health 与 /ready 顶层探针端点
'''

from datetime import datetime, timezone

from fastapi import APIRouter

router = APIRouter()

_SERVICE_VERSION = "0.7.1"


@router.get("/health", tags=["meta"], summary="存活探针")
def health() -> dict:
    '''
    :brief 存活探针
    :return status/ts/version 三元组
    '''
    return {
        "status": "ok",
        "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "version": _SERVICE_VERSION,
    }


@router.get("/ready", tags=["meta"], summary="就绪探针")
def ready() -> dict:
    '''
    :brief 就绪探针
    :return ready 标志
    '''
    return {"ready": True}
