'''
:brief 地图模块 Pydantic 模型
:desc 定义地图信息、创建请求及栅格数据传输模型。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import base64
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class MapInfo(BaseModel):
    '''
    :brief 地图基本信息（不含栅格数据）
    '''
    id: str
    device_id: str
    name: str
    resolution: float = Field(description="米/像素")
    width: int
    height: int
    created_at: datetime

    model_config = {"from_attributes": True}


class MapCreate(BaseModel):
    '''
    :brief 创建地图请求
    '''
    device_id: str
    name: str = "default"


class MapData(BaseModel):
    '''
    :brief 地图完整数据（含 Base64 编码栅格）
    '''
    map_info: MapInfo
    grid_data: Optional[str] = Field(
        default=None,
        description="Base64 编码的栅格二进制数据",
    )

    @staticmethod
    def encode_grid(raw: bytes) -> str:
        '''
        :brief 将原始栅格字节编码为 Base64 字符串
        :param raw: 原始字节
        :return Base64 字符串
        '''
        return base64.b64encode(raw).decode("ascii")

    @staticmethod
    def decode_grid(encoded: str) -> bytes:
        '''
        :brief 将 Base64 字符串解码为原始字节
        :param encoded: Base64 字符串
        :return 原始字节
        '''
        return base64.b64decode(encoded)


class RobotStreamFrame(BaseModel):
    '''
    :brief 机器人到后端/算力端的统一流帧信封
    '''
    device_id: str
    stream: str = Field(description="lidar_scan / odometry / imu / health / camera_frame")
    timestamp: float
    sequence: int = 0
    source_mode: str = Field(default="real", description="real / replay / debug")
    payload: Dict[str, Any] = Field(default_factory=dict)
    quality: Dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None
    trace_id: Optional[str] = None


class MappingSessionCreate(BaseModel):
    '''
    :brief 创建建图会话请求
    '''
    source_mode: str = "real"
    required_streams: List[str] = Field(default_factory=lambda: ["lidar_scan", "odometry", "imu", "health"])
    optional_streams: List[str] = Field(default_factory=lambda: ["camera_frame", "depth", "detection"])
    trace_id: Optional[str] = None


class MappingSessionInfo(BaseModel):
    '''
    :brief 建图会话与算力任务合同
    '''
    session_id: str
    session_key: str
    device_id: str
    status: str
    source_mode: str
    compute_job_id: str
    compute_status: str
    robot_stream_url: str
    frontend_ws_url: str
    required_streams: List[str]
    optional_streams: List[str]
    stream_contract: Dict[str, Any]
    created_at: datetime


class ComputeJobProgress(BaseModel):
    '''
    :brief 算力端任务进度上报
    '''
    status: str = Field(description="queued/running/uploading_artifact/succeeded/failed/cancelled/fallback_local")
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    message: str = ""


class ComputeJobCancelRequest(BaseModel):
    '''
    :brief 取消算力端任务请求
    '''
    reason: str = ""


class ComputeArtifactReport(BaseModel):
    '''
    :brief 算力端地图产物上报
    '''
    artifact_uri: str
    checksum: str
    map_version: str
    quality: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    status: str = "candidate"


class ComputeJobInfo(BaseModel):
    '''
    :brief 算力端任务状态
    '''
    job_id: str
    session_id: str
    device_id: str
    status: str
    progress: float
    message: str = ""
    source_mode: str
    trace_id: Optional[str] = None
    updated_at: datetime


class MapArtifactInfo(BaseModel):
    '''
    :brief 地图产物状态
    '''
    artifact_id: str
    job_id: str
    session_id: str
    device_id: str
    artifact_uri: str
    checksum: str
    map_version: str
    status: str
    quality: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class MapActivationRequest(BaseModel):
    '''
    :brief 候选地图激活请求
    '''
    quality_passed: bool = False
    robot_verified: bool = False
    user_confirmed: bool = False
    engineering_override: bool = False
    reason: str = ""


class MapActivationResult(BaseModel):
    '''
    :brief 候选地图激活结果
    '''
    artifact_id: str
    map_version: str
    status: str
    activated: bool
    reason: str = ""
    previous_active_archived: int = 0


class RegionSuggestionCreate(BaseModel):
    '''
    :brief 算力端地图区域建议
    '''
    suggested_name: str = ""
    region_type: str = "room"
    geometry: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RegionSuggestionBatch(BaseModel):
    '''
    :brief 区域建议批量上报
    '''
    suggestions: List[RegionSuggestionCreate] = Field(default_factory=list)


class RegionConfirmationRequest(BaseModel):
    '''
    :brief 区域确认请求
    '''
    confirmed_name: str
    user_confirmed: bool = False
    robot_accepted: bool = False
    reject: bool = False
    reason: str = ""


class RegionSuggestionInfo(BaseModel):
    '''
    :brief 区域建议状态
    '''
    region_id: str
    artifact_id: str
    session_id: str
    device_id: str
    map_version: str
    suggested_name: str
    confirmed_name: str = ""
    region_type: str
    geometry: Dict[str, Any]
    confidence: float
    status: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ArtifactUploadUrlResponse(BaseModel):
    '''
    :brief 产物上传预签名 URL 响应
    '''
    artifact_id: str
    upload_url: str
    cos_key: Optional[str] = None
    expires_in: int = Field(description="URL 有效期（秒）")
    storage: str = Field(description="cos 或 local")


class ArtifactDownloadUrlResponse(BaseModel):
    '''
    :brief 产物下载预签名 URL 响应
    '''
    artifact_id: str
    download_url: str
    cos_key: Optional[str] = None
    expires_in: int = Field(description="URL 有效期（秒）")
    storage: str = Field(description="cos 或 local")
