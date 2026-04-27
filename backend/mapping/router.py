'''
:brief 地图模块 REST 路由
:desc 提供地图 CRUD、建图启停及栅格图片导出端点。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import io
import json
import logging
import uuid
from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from PIL import Image
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import get_current_user
from backend.auth.permissions import check_device_access
from backend.compute_worker import cancel_mapping_job, enqueue_mapping_job
from backend.control.command_builder import CommandBuilder
from backend.database.models import (
    ComputeMappingJob,
    Device,
    Map,
    MapArtifact,
    MapRegionSuggestion,
    MappingSession,
    User,
)
from backend.database.session import get_db
from backend.mqtt_bridge.handlers.control import send_control_command
from backend.mapping.map_store import delete_map, list_maps, load_map, save_map
from backend.mapping.cos_storage import get_cos_storage
from backend.mapping.schemas import (
    ArtifactDownloadUrlResponse,
    ArtifactUploadUrlResponse,
    ComputeArtifactReport,
    ComputeJobCancelRequest,
    ComputeJobInfo,
    ComputeJobProgress,
    MapArtifactInfo,
    MapActivationRequest,
    MapActivationResult,
    MapData,
    MapInfo,
    MappingSessionCreate,
    MappingSessionInfo,
    RegionConfirmationRequest,
    RegionSuggestionBatch,
    RegionSuggestionInfo,
)
from backend.mapping.slam_processor import slam_processor
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()

_SOURCE_MODES = {"real", "replay", "debug"}
_SESSION_STATUSES = {"recording", "stopping", "candidate", "verifying", "accepted", "active", "stale", "rejected", "archived"}
_COMPUTE_STATUSES = {"queued", "running", "uploading_artifact", "succeeded", "failed", "cancelled", "fallback_local"}
_ARTIFACT_STATUSES = {"candidate", "verifying", "accepted", "active", "rejected", "archived"}
_REGION_STATUSES = {"suggested", "confirmed", "rejected", "stale"}


# ── 查询 ────────────────────────────────────────────────────


@router.get("/", response_model=ApiResponse)
def api_list_maps(
    device_id: Optional[str] = Query(None, description="按设备 ID 过滤"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 列出地图
    :param device_id: 可选设备 ID 过滤
    :return 地图信息列表
    '''
    maps = list_maps(db, device_id=device_id)
    items = [MapInfo.model_validate(m) for m in maps]
    return ApiResponse(data=[item.model_dump() for item in items])


@router.post("/{device_id}/sessions", response_model=ApiResponse)
def api_create_mapping_session(
    device_id: str,
    req: MappingSessionCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 创建后端协调的真实建图会话与算力任务
    :desc 返回机器人上行流、前端状态流、算力任务与流帧合同；不声明建图成功。
    '''
    if req.source_mode not in _SOURCE_MODES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"非法 source_mode: {req.source_mode}")

    device = check_device_access(_user, device_id, db, required_role="operator")
    if not device.is_online:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"设备离线: {device_id}")

    session_key = f"map-{device_id}-{uuid.uuid4().hex[:12]}"
    stream_contract = _stream_contract(device_id, session_key, req)
    session_obj = MappingSession(
        device_id=device.id,
        session_key=session_key,
        status="recording",
        source_mode=req.source_mode,
        required_streams_json=json.dumps(req.required_streams, ensure_ascii=False),
        optional_streams_json=json.dumps(req.optional_streams, ensure_ascii=False),
        stream_contract_json=json.dumps(stream_contract, ensure_ascii=False),
    )
    db.add(session_obj)
    db.flush()
    job = ComputeMappingJob(
        session_id=session_obj.id,
        device_id=device.id,
        status="queued",
        progress=0.0,
        source_mode=req.source_mode,
        trace_id=req.trace_id or session_key,
    )
    db.add(job)
    db.commit()
    db.refresh(session_obj)
    db.refresh(job)
    enqueue_mapping_job(db, job.id)

    slam_processor.reset_map(device_id)
    _publish_control_command(device_id, "mapping.start", {
        "session_id": session_obj.id,
        "session_key": session_key,
        "source_mode": req.source_mode,
        "required_streams": req.required_streams,
        "optional_streams": req.optional_streams,
    })

    return ApiResponse(
        message="建图会话已创建，等待机器人真实流和算力端处理",
        data=_session_info(device_id, session_obj, job).model_dump(),
    )


@router.get("/sessions", response_model=ApiResponse)
def api_list_mapping_sessions(
    device_id: Optional[str] = Query(None, description="按设备 ID 过滤"),
    status_filter: Optional[str] = Query(None, alias="status", description="按会话状态过滤"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询建图会话列表，供 Monitor/后台观测使用
    '''
    query = db.query(MappingSession).join(Device, MappingSession.device_id == Device.id)
    if device_id:
        query = query.filter(Device.device_id == device_id)
    if status_filter:
        query = query.filter(MappingSession.status == status_filter)
    rows = query.order_by(MappingSession.created_at.desc()).limit(limit).all()
    items = []
    for session_obj in rows:
        job = db.query(ComputeMappingJob).filter(ComputeMappingJob.session_id == session_obj.id).first()
        device = db.query(Device).filter(Device.id == session_obj.device_id).first()
        if job and device:
            items.append(_session_info(device.device_id, session_obj, job).model_dump())
    return ApiResponse(data={"items": items, "total": len(items)})


@router.get("/sessions/{session_id}", response_model=ApiResponse)
def api_get_mapping_session(
    session_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询建图会话与算力任务状态
    '''
    session_obj = db.query(MappingSession).filter(MappingSession.id == session_id).first()
    if session_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="建图会话不存在")
    job = db.query(ComputeMappingJob).filter(ComputeMappingJob.session_id == session_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="算力任务不存在")
    device = db.query(Device).filter(Device.id == session_obj.device_id).first()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="设备不存在")
    return ApiResponse(data=_session_info(device.device_id, session_obj, job).model_dump())


@router.get("/compute/jobs", response_model=ApiResponse)
def api_list_compute_jobs(
    device_id: Optional[str] = Query(None, description="按设备 ID 过滤"),
    status_filter: Optional[str] = Query(None, alias="status", description="按任务状态过滤"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询算力建图任务列表
    '''
    query = db.query(ComputeMappingJob).join(Device, ComputeMappingJob.device_id == Device.id)
    if device_id:
        query = query.filter(Device.device_id == device_id)
    if status_filter:
        query = query.filter(ComputeMappingJob.status == status_filter)
    rows = query.order_by(ComputeMappingJob.created_at.desc()).limit(limit).all()
    items = []
    for job in rows:
        device = db.query(Device).filter(Device.id == job.device_id).first()
        items.append(_job_info(job, device.device_id if device else job.device_id).model_dump())
    return ApiResponse(data={"items": items, "total": len(items)})


@router.get("/compute/jobs/{job_id}", response_model=ApiResponse)
def api_get_compute_job(
    job_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询单个算力建图任务状态
    '''
    job = _get_job_or_404(job_id, db)
    device = db.query(Device).filter(Device.id == job.device_id).first()
    return ApiResponse(data=_job_info(job, device.device_id if device else job.device_id).model_dump())


@router.post("/compute/jobs/{job_id}/enqueue", response_model=ApiResponse)
def api_enqueue_compute_job(
    job_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 将失败/取消/待排队任务重新置入 worker 队列
    '''
    try:
        job = enqueue_mapping_job(db, job_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    device = db.query(Device).filter(Device.id == job.device_id).first()
    return ApiResponse(message="算力任务已入队", data=_job_info(job, device.device_id if device else job.device_id).model_dump())


@router.post("/compute/jobs/{job_id}/cancel", response_model=ApiResponse)
def api_cancel_compute_job(
    job_id: str,
    req: ComputeJobCancelRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 取消排队中或运行中的算力建图任务
    '''
    try:
        job = cancel_mapping_job(db, job_id, req.reason)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    device = db.query(Device).filter(Device.id == job.device_id).first()
    return ApiResponse(message="算力任务已取消", data=_job_info(job, device.device_id if device else job.device_id).model_dump())


@router.get("/compute/jobs/{job_id}/artifacts", response_model=ApiResponse)
def api_list_compute_job_artifacts(
    job_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询单个算力任务产物
    '''
    _get_job_or_404(job_id, db)
    rows = db.query(MapArtifact).filter(MapArtifact.job_id == job_id).order_by(MapArtifact.created_at.desc()).all()
    device_ids = {row.device_id for row in rows}
    devices = {
        dev.id: dev.device_id
        for dev in db.query(Device).filter(Device.id.in_(device_ids)).all()
    } if device_ids else {}
    return ApiResponse(
        data={
            "items": [_artifact_info(row, devices.get(row.device_id, row.device_id)).model_dump() for row in rows],
            "total": len(rows),
        }
    )


@router.get("/artifacts", response_model=ApiResponse)
def api_list_map_artifacts(
    device_id: Optional[str] = Query(None, description="按设备 ID 过滤"),
    job_id: Optional[str] = Query(None, description="按算力任务 ID 过滤"),
    status_filter: Optional[str] = Query(None, alias="status", description="按产物状态过滤"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询候选/激活地图产物列表
    '''
    query = db.query(MapArtifact).join(Device, MapArtifact.device_id == Device.id)
    if device_id:
        query = query.filter(Device.device_id == device_id)
    if job_id:
        query = query.filter(MapArtifact.job_id == job_id)
    if status_filter:
        query = query.filter(MapArtifact.status == status_filter)
    rows = query.order_by(MapArtifact.created_at.desc()).limit(limit).all()
    items = []
    for artifact in rows:
        device = db.query(Device).filter(Device.id == artifact.device_id).first()
        items.append(_artifact_info(artifact, device.device_id if device else artifact.device_id).model_dump())
    return ApiResponse(data={"items": items, "total": len(items)})


@router.post("/compute/jobs/{job_id}/progress", response_model=ApiResponse)
def api_update_compute_job_progress(
    job_id: str,
    req: ComputeJobProgress,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 算力端上报建图任务进度
    '''
    if req.status not in _COMPUTE_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"非法任务状态: {req.status}")
    job = _get_job_or_404(job_id, db)
    job.status = req.status
    job.progress = req.progress
    job.message = req.message
    session_obj = db.query(MappingSession).filter(MappingSession.id == job.session_id).first()
    if session_obj and req.status in {"failed", "cancelled", "fallback_local"}:
        session_obj.status = "stale" if req.status == "fallback_local" else "rejected"
    elif session_obj and req.status == "succeeded":
        session_obj.status = "candidate"
    db.commit()
    db.refresh(job)
    device = db.query(Device).filter(Device.id == job.device_id).first()
    return ApiResponse(message="算力任务进度已更新", data=_job_info(job, device.device_id if device else job.device_id).model_dump())


@router.post("/compute/jobs/{job_id}/artifacts", response_model=ApiResponse)
def api_report_compute_artifact(
    job_id: str,
    req: ComputeArtifactReport,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 算力端上报候选地图产物
    :desc 仅创建候选产物，不自动激活地图；激活仍需质量门、车端验证和用户确认。
    '''
    if req.status not in _ARTIFACT_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"非法产物状态: {req.status}")
    if not req.artifact_uri or not req.checksum:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="artifact_uri 和 checksum 必填")
    job = _get_job_or_404(job_id, db)
    artifact = MapArtifact(
        job_id=job.id,
        session_id=job.session_id,
        device_id=job.device_id,
        artifact_uri=req.artifact_uri,
        checksum=req.checksum,
        map_version=req.map_version,
        status=req.status,
        quality_json=json.dumps(req.quality, ensure_ascii=False),
        metadata_json=json.dumps(req.metadata, ensure_ascii=False),
    )
    job.status = "succeeded"
    job.progress = 1.0
    job.message = "artifact reported"
    session_obj = db.query(MappingSession).filter(MappingSession.id == job.session_id).first()
    if session_obj:
        session_obj.status = "candidate"
    db.add(artifact)
    db.commit()
    db.refresh(artifact)
    device = db.query(Device).filter(Device.id == artifact.device_id).first()
    return ApiResponse(
        message="候选地图产物已记录，等待验证和激活",
        data=_artifact_info(artifact, device.device_id if device else artifact.device_id).model_dump(),
    )


@router.post("/artifacts/{artifact_id}/activation", response_model=ApiResponse)
def api_activate_map_artifact(
    artifact_id: str,
    req: MapActivationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    '''
    :brief 激活候选地图产物
    :desc 普通路径必须满足质量门、车端验证和用户确认；工程 override 仅限 admin。
    '''
    artifact = db.query(MapArtifact).filter(MapArtifact.id == artifact_id).first()
    if artifact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图产物不存在")

    missing = []
    if not req.quality_passed:
        missing.append("quality_passed")
    if not req.robot_verified:
        missing.append("robot_verified")
    if not req.user_confirmed:
        missing.append("user_confirmed")

    if missing and not req.engineering_override:
        artifact.status = "rejected"
        artifact.metadata_json = _merge_json(artifact.metadata_json, {
            "activation_rejected_reason": f"missing gates: {', '.join(missing)}",
            "activation_request": req.model_dump(),
        })
        db.commit()
        return ApiResponse(
            success=False,
            message="地图激活门禁未通过",
            data=MapActivationResult(
                artifact_id=artifact.id,
                map_version=artifact.map_version,
                status=artifact.status,
                activated=False,
                reason=f"missing gates: {', '.join(missing)}",
            ).model_dump(),
        )

    if missing and req.engineering_override and user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="仅管理员可执行工程 override")

    archived = (
        db.query(MapArtifact)
        .filter(MapArtifact.device_id == artifact.device_id)
        .filter(MapArtifact.status == "active")
        .filter(MapArtifact.id != artifact.id)
        .update({"status": "archived"}, synchronize_session=False)
    )

    artifact.status = "active"
    artifact.metadata_json = _merge_json(artifact.metadata_json, {
        "activation": {
            "quality_passed": req.quality_passed,
            "robot_verified": req.robot_verified,
            "user_confirmed": req.user_confirmed,
            "engineering_override": req.engineering_override,
            "reason": req.reason,
            "activated_by": user.id,
        }
    })
    session_obj = db.query(MappingSession).filter(MappingSession.id == artifact.session_id).first()
    if session_obj:
        session_obj.status = "active"
    db.commit()
    return ApiResponse(
        message="地图产物已激活",
        data=MapActivationResult(
            artifact_id=artifact.id,
            map_version=artifact.map_version,
            status=artifact.status,
            activated=True,
            reason=req.reason,
            previous_active_archived=archived,
        ).model_dump(),
    )


@router.post("/artifacts/{artifact_id}/upload_url", response_model=ApiResponse)
def api_artifact_upload_url(
    artifact_id: str,
    content_type: str = Query("application/octet-stream", description="内容类型"),
    expires: int = Query(3600, ge=60, le=86400, description="有效期（秒）"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 生成地图产物上传预签名 URL
    :param artifact_id: 产物 ID
    :return 预签名上传 URL 和存储信息
    '''
    artifact = db.query(MapArtifact).filter(MapArtifact.id == artifact_id).first()
    if artifact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图产物不存在")

    storage = get_cos_storage()
    result = storage.generate_upload_url(artifact_id, content_type=content_type, expires=expires)

    # 如果 COS 生成了 key，同步到数据库
    if result.get("cos_key"):
        artifact.cos_key = result["cos_key"]
        db.commit()

    return ApiResponse(
        data=ArtifactUploadUrlResponse(
            artifact_id=artifact_id,
            upload_url=result["url"],
            cos_key=result.get("cos_key"),
            expires_in=result["expires_in"],
            storage=result["storage"],
        ).model_dump(),
    )


@router.get("/artifacts/{artifact_id}/download_url", response_model=ApiResponse)
def api_artifact_download_url(
    artifact_id: str,
    expires: int = Query(3600, ge=60, le=86400, description="有效期（秒）"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 生成地图产物下载预签名 URL
    :param artifact_id: 产物 ID
    :return 预签名下载 URL 和存储信息
    '''
    artifact = db.query(MapArtifact).filter(MapArtifact.id == artifact_id).first()
    if artifact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图产物不存在")

    storage = get_cos_storage()
    result = storage.generate_download_url(artifact_id, expires=expires)

    return ApiResponse(
        data=ArtifactDownloadUrlResponse(
            artifact_id=artifact_id,
            download_url=result["url"],
            cos_key=result.get("cos_key"),
            expires_in=result["expires_in"],
            storage=result["storage"],
        ).model_dump(),
    )


@router.post("/artifacts/{artifact_id}/verify", response_model=ApiResponse)
def api_artifact_verify(
    artifact_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 校验地图产物完整性（COS: HEAD 取 ETag；本地: SHA256）
    :param artifact_id: 产物 ID
    :return 校验结果
    '''
    artifact = db.query(MapArtifact).filter(MapArtifact.id == artifact_id).first()
    if artifact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图产物不存在")

    storage = get_cos_storage()
    result = storage.verify_checksum(artifact_id, artifact.checksum)

    return ApiResponse(
        message="校验通过" if result["verified"] else "校验失败",
        data=result,
    )


@router.post("/artifacts/{artifact_id}/regions", response_model=ApiResponse)
def api_report_region_suggestions(
    artifact_id: str,
    req: RegionSuggestionBatch,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 算力端上报房间/空间区域建议
    :desc 建议不会成为可执行导航目标，必须用户确认且车端接受。
    '''
    artifact = db.query(MapArtifact).filter(MapArtifact.id == artifact_id).first()
    if artifact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图产物不存在")
    created = []
    for item in req.suggestions:
        region = MapRegionSuggestion(
            artifact_id=artifact.id,
            session_id=artifact.session_id,
            device_id=artifact.device_id,
            map_version=artifact.map_version,
            suggested_name=item.suggested_name,
            region_type=item.region_type,
            geometry_json=json.dumps(item.geometry, ensure_ascii=False),
            confidence=item.confidence,
            status="suggested",
            metadata_json=json.dumps(item.metadata, ensure_ascii=False),
        )
        db.add(region)
        created.append(region)
    db.commit()
    for region in created:
        db.refresh(region)
    device = db.query(Device).filter(Device.id == artifact.device_id).first()
    return ApiResponse(
        message="区域建议已记录，等待用户确认和车端接受",
        data={
            "items": [
                _region_info(region, device.device_id if device else region.device_id).model_dump()
                for region in created
            ],
            "total": len(created),
        },
    )


@router.get("/artifacts/{artifact_id}/regions", response_model=ApiResponse)
def api_list_region_suggestions(
    artifact_id: str,
    status_filter: Optional[str] = Query(None, alias="status", description="按区域状态过滤"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询地图产物的区域建议
    '''
    query = db.query(MapRegionSuggestion).filter(MapRegionSuggestion.artifact_id == artifact_id)
    if status_filter:
        query = query.filter(MapRegionSuggestion.status == status_filter)
    rows = query.order_by(MapRegionSuggestion.created_at.asc()).all()
    device_ids = {row.device_id for row in rows}
    devices = {
        dev.id: dev.device_id
        for dev in db.query(Device).filter(Device.id.in_(device_ids)).all()
    } if device_ids else {}
    return ApiResponse(
        data={
            "items": [_region_info(row, devices.get(row.device_id, row.device_id)).model_dump() for row in rows],
            "total": len(rows),
        }
    )


@router.post("/regions/{region_id}/confirmation", response_model=ApiResponse)
def api_confirm_region_suggestion(
    region_id: str,
    req: RegionConfirmationRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 用户确认/拒绝区域建议并记录车端接受状态
    '''
    region = db.query(MapRegionSuggestion).filter(MapRegionSuggestion.id == region_id).first()
    if region is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="区域建议不存在")
    if req.reject:
        region.status = "rejected"
        region.metadata_json = _merge_json(region.metadata_json, {"reject_reason": req.reason})
    elif req.user_confirmed and req.robot_accepted:
        region.status = "confirmed"
        region.confirmed_name = req.confirmed_name
        region.metadata_json = _merge_json(region.metadata_json, {"confirmation_reason": req.reason})
    else:
        region.status = "suggested"
        region.confirmed_name = req.confirmed_name if req.user_confirmed else ""
        region.metadata_json = _merge_json(region.metadata_json, {
            "pending_gates": {
                "user_confirmed": req.user_confirmed,
                "robot_accepted": req.robot_accepted,
            },
            "reason": req.reason,
        })
    db.commit()
    db.refresh(region)
    device = db.query(Device).filter(Device.id == region.device_id).first()
    return ApiResponse(
        message="区域建议状态已更新",
        data=_region_info(region, device.device_id if device else region.device_id).model_dump(),
    )


@router.get("/{map_id}", response_model=ApiResponse)
def api_get_map(
    map_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取地图详情（含 Base64 栅格数据）
    :param map_id: 地图 ID
    :return 地图完整数据
    '''
    map_obj = load_map(db, map_id)
    if map_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图不存在")

    info = MapInfo.model_validate(map_obj)
    grid_b64 = MapData.encode_grid(map_obj.grid_data) if map_obj.grid_data else None
    data = MapData(map_info=info, grid_data=grid_b64)
    return ApiResponse(data=data.model_dump())


@router.get("/{map_id}/image")
def api_get_map_image(
    map_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取地图栅格 PNG 图片
    :param map_id: 地图 ID
    :return PNG 图片流
    '''
    map_obj = load_map(db, map_id)
    if map_obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图不存在")
    if not map_obj.grid_data or map_obj.width == 0 or map_obj.height == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图无栅格数据")

    grid = np.frombuffer(map_obj.grid_data, dtype=np.float32).reshape(
        map_obj.height, map_obj.width,
    )
    img = _grid_to_image(grid)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


# ── 建图控制 ────────────────────────────────────────────────


@router.post("/{device_id}/start", response_model=ApiResponse)
def api_start_mapping(
    device_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 启动建图
    :param device_id: 设备 ID
    :return 操作结果
    '''
    _get_device_or_404(device_id, db)

    # 重置内存中旧地图
    slam_processor.reset_map(device_id)

    # 通过共享控制协议通知设备开始建图
    _publish_control_command(device_id, "mapping.start")

    logger.info("[Mapping] device=%s 建图已启动", device_id)
    return ApiResponse(message="建图已启动")


@router.post("/{device_id}/stop", response_model=ApiResponse)
def api_stop_mapping(
    device_id: str,
    name: str = Query("default", description="保存的地图名称"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 停止建图并保存当前地图
    :param device_id: 设备 ID
    :param name: 地图名称
    :return 保存后的地图信息
    '''
    device = _get_device_or_404(device_id, db)

    grid = slam_processor.get_current_map(device_id)
    if grid is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前无建图数据")

    # 保存到数据库（使用 device 内部主键作为外键）
    h, w = grid.shape
    map_obj = save_map(
        db,
        device_id=device.id,
        name=name,
        grid=grid,
        resolution=slam_processor._resolution,
        width=w,
        height=h,
    )

    # 通过共享控制协议通知设备停止建图
    _publish_control_command(device_id, "mapping.stop")

    logger.info("[Mapping] device=%s 建图已停止，地图 id=%s", device_id, map_obj.id)
    info = MapInfo.model_validate(map_obj)
    return ApiResponse(message="建图已停止并保存", data=info.model_dump())


# ── 删除 ────────────────────────────────────────────────────


@router.delete("/{map_id}", response_model=ApiResponse)
def api_delete_map(
    map_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 删除地图
    :param map_id: 地图 ID
    :return 操作结果
    '''
    if not delete_map(db, map_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="地图不存在")
    return ApiResponse(message="地图已删除")


# ── 辅助 ────────────────────────────────────────────────────


def _grid_to_image(grid: np.ndarray) -> Image.Image:
    '''
    :brief 将对数几率栅格转换为灰度图
    :param grid: float32 栅格数组
    :return PIL 灰度图像（0=黑/占据, 128=未知, 255=白/空闲）
    '''
    # 将 log-odds 映射到 [0, 255]：负值(free)→白, 正值(occ)→黑, 0→灰
    normalized = 1.0 / (1.0 + np.exp(-grid))           # sigmoid → [0,1]
    pixels = ((1.0 - normalized) * 255).astype(np.uint8)  # 反转：occupied=黑
    return Image.fromarray(pixels, mode="L")


def _get_device_or_404(device_id: str, db: Session) -> Device:
    '''
    :brief 查询设备，不存在则抛出 404
    '''
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="设备不存在")
    return device


def _get_job_or_404(job_id: str, db: Session) -> ComputeMappingJob:
    '''
    :brief 查询算力端任务，不存在则抛出 404
    '''
    job = db.query(ComputeMappingJob).filter(ComputeMappingJob.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="算力任务不存在")
    return job


def _stream_contract(device_id: str, session_key: str, req: MappingSessionCreate) -> dict:
    '''
    :brief 构造建图上行流帧合同
    '''
    return {
        "version": "1.0.0",
        "device_id": device_id,
        "session_key": session_key,
        "frame_encoding": "msgpack",
        "source_mode": req.source_mode,
        "streams": {
            "lidar_scan": {"required": "lidar_scan" in req.required_streams, "payload": "LaserScan-like dict"},
            "odometry": {"required": "odometry" in req.required_streams, "payload": "{x,y,theta,linear,angular}"},
            "imu": {"required": "imu" in req.required_streams, "payload": "{ax,ay,az,gx,gy,gz,calibrated}"},
            "health": {"required": "health" in req.required_streams, "payload": "{battery,cpu_temp,fps,errors}"},
            "camera_frame": {"required": False, "payload": "JPEG/H264 reference or frame metadata"},
        },
        "required_fields": ["device_id", "stream", "timestamp", "sequence", "source_mode", "payload"],
        "no_mock": True,
    }


def _session_info(device_id: str, session_obj: MappingSession, job: ComputeMappingJob) -> MappingSessionInfo:
    '''
    :brief ORM 会话转 API 模型
    '''
    return MappingSessionInfo(
        session_id=session_obj.id,
        session_key=session_obj.session_key,
        device_id=device_id,
        status=session_obj.status,
        source_mode=session_obj.source_mode,
        compute_job_id=job.id,
        compute_status=job.status,
        robot_stream_url=f"/ws/stream/{device_id}?session_id={session_obj.id}",
        frontend_ws_url=f"/ws/monitor/{device_id}",
        required_streams=json.loads(session_obj.required_streams_json or "[]"),
        optional_streams=json.loads(session_obj.optional_streams_json or "[]"),
        stream_contract=json.loads(session_obj.stream_contract_json or "{}"),
        created_at=session_obj.created_at,
    )


def _job_info(job: ComputeMappingJob, public_device_id: Optional[str] = None) -> ComputeJobInfo:
    '''
    :brief ORM 算力任务转 API 模型
    '''
    return ComputeJobInfo(
        job_id=job.id,
        session_id=job.session_id,
        device_id=public_device_id or job.device_id,
        status=job.status,
        progress=job.progress,
        message=job.message or "",
        source_mode=job.source_mode,
        trace_id=job.trace_id,
        updated_at=job.updated_at,
    )


def _artifact_info(artifact: MapArtifact, public_device_id: Optional[str] = None) -> MapArtifactInfo:
    '''
    :brief ORM 产物转 API 模型
    '''
    return MapArtifactInfo(
        artifact_id=artifact.id,
        job_id=artifact.job_id,
        session_id=artifact.session_id,
        device_id=public_device_id or artifact.device_id,
        artifact_uri=artifact.artifact_uri,
        checksum=artifact.checksum,
        map_version=artifact.map_version,
        status=artifact.status,
        quality=json.loads(artifact.quality_json or "{}"),
        metadata=json.loads(artifact.metadata_json or "{}"),
        created_at=artifact.created_at,
    )


def _region_info(region: MapRegionSuggestion, public_device_id: Optional[str] = None) -> RegionSuggestionInfo:
    '''
    :brief ORM 区域建议转 API 模型
    '''
    return RegionSuggestionInfo(
        region_id=region.id,
        artifact_id=region.artifact_id,
        session_id=region.session_id,
        device_id=public_device_id or region.device_id,
        map_version=region.map_version,
        suggested_name=region.suggested_name,
        confirmed_name=region.confirmed_name,
        region_type=region.region_type,
        geometry=json.loads(region.geometry_json or "{}"),
        confidence=region.confidence,
        status=region.status,
        metadata=json.loads(region.metadata_json or "{}"),
        created_at=region.created_at,
    )


def _merge_json(raw: Optional[str], update: dict) -> str:
    '''
    :brief 合并 JSON 文本字段
    '''
    data = json.loads(raw or "{}")
    data.update(update)
    return json.dumps(data, ensure_ascii=False)


def _publish_control_command(device_id: str, action: str, params: Optional[dict] = None) -> None:
    '''
    :brief 通过 MQTT 控制 Topic 发送共享 Action Registry 指令（安全失败）
    :param device_id: 设备 ID
    :param action: 产品级 op
    :param params: 指令参数
    '''
    try:
        from backend.mqtt_bridge.client import mqtt_bridge
        send_control_command(mqtt_bridge, device_id, CommandBuilder._make(action, params or {}))
    except Exception as e:
        logger.warning("[Mapping] MQTT 发送失败: %s", e)
