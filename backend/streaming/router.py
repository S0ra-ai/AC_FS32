'''
:brief 流式数据 REST 路由
:desc 提供设备相机状态和后端中继 MJPEG 入口。

:author AC_FS32
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add camera relay endpoints
'''
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPBearer
from fastapi.responses import StreamingResponse

from backend.auth.jwt_handler import get_current_user, verify_token
from backend.database.models import User
from backend.database.session import get_db
from backend.schemas.common import ApiResponse
from backend.streaming.camera_relay import camera_relay

router = APIRouter()


async def _auth_mjpeg(
    token: str | None = Query(None),
    credentials=Depends(HTTPBearer(auto_error=False)),
    db=Depends(get_db),
) -> User:
    '''
    :brief MJPEG 流认证：支持 Authorization 头或 ?token= query 参数
    :desc <img> 标签无法发送 HTTP 头，MJPEG 流需要通过 URL query 传递 JWT。
          优先使用 Authorization 头，fallback 到 query ?token=。
    '''
    # 优先使用 Authorization header
    if credentials is not None:
        payload = verify_token(credentials.credentials)
    elif token:
        payload = verify_token(token)
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供认证凭证（需 Authorization 头或 ?token= 参数）",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id: str | None = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌载荷无效",
        )
    from backend.database.models import User as UserModel
    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已禁用",
        )
    return user


@router.get("/{device_id}/camera/status", response_model=ApiResponse)
def api_camera_status(device_id: str, _user: User = Depends(get_current_user)):
    '''
    :brief 获取设备相机中继状态
    '''
    return ApiResponse(data=camera_relay.get_status(device_id))


@router.get("/{device_id}/camera/latest")
def api_camera_latest(device_id: str, _user: User = Depends(get_current_user)):
    '''
    :brief 获取设备最新 JPEG 帧
    '''
    frame = camera_relay.get_latest(device_id)
    if frame is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="相机实时帧不可用")
    return StreamingResponse(
        iter([frame.data]),
        media_type=frame.content_type,
        headers={
            "X-Source-Mode": frame.source_mode,
            "X-Frame-Sequence": str(frame.sequence),
            "X-Frame-Timestamp": str(frame.timestamp),
        },
    )


@router.get("/{device_id}/camera.mjpg")
def api_camera_mjpeg(device_id: str, _user: User = Depends(_auth_mjpeg)):
    '''
    :brief 后端中继 MJPEG 流
    :desc 没有真实相机帧时返回 503，不生成占位图。
    '''
    if camera_relay.get_latest(device_id) is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="相机实时帧不可用")

    def _stream():
        last_sequence = -1
        while True:
            frame = camera_relay.get_latest(device_id)
            if frame is None:
                break
            if frame.sequence != last_sequence:
                last_sequence = frame.sequence
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    + f"X-Source-Mode: {frame.source_mode}\r\n".encode("ascii")
                    + f"X-Frame-Sequence: {frame.sequence}\r\n\r\n".encode("ascii")
                    + frame.data
                    + b"\r\n"
                )
            time.sleep(0.1)

    return StreamingResponse(
        _stream(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
