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
from typing import Optional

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
