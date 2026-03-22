'''
:brief 核心数据缓冲模块
:description
    提供系统级的大数据对象存储和生命周期管理。
    用于存储图像、点云、音频等大体量数据，支持显式的生命周期控制。

:author k1d
:date 2025/12/27
:version 0.2.0
:history
    0.2.0 - 2026/03/22
        :brief put() 支持自定义 data_id 参数，兼容 put(data_id, payload, metadata) 调用
    0.1.0 - 2025/12/27
        :brief First Commit
'''
import logging
import threading
import time
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

class DataStatus(Enum):
    '''
    :brief 数据生命周期状态
    '''
    CREATED = "created"
    AVAILABLE = "available"
    RELEASED = "released"

@dataclass
class _DataItem:
    '''
    :brief 内部数据项封装
    '''
    data_id: str
    payload: Any
    metadata: Dict[str, Any]
    status: DataStatus = DataStatus.CREATED
    created_at: float = field(default_factory=time.time)

class DataBuffer:
    '''
    :brief 系统级大数据对象仓库
    
    :desc
        用于存储和管理系统产生的大体量数据（如图像、点云、大数组）
        提供显式的生命周期管理（创建 -> 可用 -> 释放）
    
    :attention
        架构约束：
            1. 系统启动时实例化一次。
            2. 线程安全。
            3. 显式生命周期管理（不自动GC）。
            4. 不承载事件或轻量状态。
    '''

    def __init__(self):
        # 核心存储：data_id -> _DataItem
        self._storage: Dict[str, _DataItem] = {}
        # 读写锁
        self._lock = threading.RLock()

    def put(self, data_id_or_payload: Any, payload_or_metadata: Any = None, metadata: Optional[dict] = None) -> str:
        '''
        :brief 存储数据对象
        
        :desc 支持两种调用方式:
            put(payload)                    → 自动生成 data_id
            put(payload, metadata)          → 自动生成 data_id + 元数据
            put(data_id, payload)           → 指定 data_id
            put(data_id, payload, metadata) → 指定 data_id + 元数据

        :param data_id_or_payload: 自定义 data_id(str) 或直接传入 payload
        :param payload_or_metadata: payload 数据 或 metadata 字典
        :param metadata: 元数据字典(仅三参数模式)
        :return str: data_id
        '''
        if isinstance(data_id_or_payload, str) and payload_or_metadata is not None and not isinstance(payload_or_metadata, dict):
            # 三参数模式: put(data_id, payload, metadata=...)
            data_id = data_id_or_payload
            payload = payload_or_metadata
        elif isinstance(data_id_or_payload, str) and isinstance(payload_or_metadata, dict):
            # put(data_id, metadata_dict) 不合理，按 put(payload, metadata) 处理
            data_id = str(uuid.uuid4())
            payload = data_id_or_payload
            metadata = payload_or_metadata
        else:
            # 原始模式: put(payload) 或 put(payload, metadata)
            data_id = str(uuid.uuid4())
            payload = data_id_or_payload
            if isinstance(payload_or_metadata, dict):
                metadata = payload_or_metadata

        if metadata is None:
            metadata = {}
            
        # 补全基础元数据
        if "timestamp" not in metadata:
            metadata["timestamp"] = time.time()
        
        item = _DataItem(
            data_id=data_id,
            payload=payload,
            metadata=metadata,
            status=DataStatus.AVAILABLE # put 完成即视为可用
        )

        with self._lock:
            self._storage[data_id] = item
            logger.debug(f"Data stored: {data_id} (Type: {type(payload).__name__})")
            
        return data_id

    def get(self, data_id: str) -> Any:
        '''
        :brief 获取数据 payload
        
        :args
            data_id (str): 数据 ID
            
        :returns
            Any: 原始数据对象。
            
        :raises
            KeyError: ID 不存在
            RuntimeError: 数据已被释放
        '''
        with self._lock:
            if data_id not in self._storage:
                raise KeyError(f"Data ID not found: {data_id}")
            
            item = self._storage[data_id]
            
            if item.status == DataStatus.RELEASED:
                raise RuntimeError(f"Data has been released: {data_id}")
                
            return item.payload

    def get_metadata(self, data_id: str) -> dict:
        '''
        :brief 获取数据元信息
        :attention
            即使数据已被释放，元信息通常仍可访问（取决于实现策略，此处保留元信息）
        
        :args
            data_id (str): 数据 ID
            
        :returns
            dict: 元数据字典
            
        :raises
            KeyError: ID 不存在
        '''
        with self._lock:
            if data_id not in self._storage:
                raise KeyError(f"Data ID not found: {data_id}")
            
            return self._storage[data_id].metadata.copy()

    def exists(self, data_id: str) -> bool:
        '''
        :brief 检查数据是否存在且未被释放
        
        :args
            data_id (str): 数据 ID
            
        :returns
            bool: True 如果数据存在且状态为 AVAILABLE，否则 False
        '''
        with self._lock:
            if data_id not in self._storage:
                return False
            return self._storage[data_id].status == DataStatus.AVAILABLE

    def release(self, data_id: str) -> None:
        '''
        :brief 释放数据对象
        
        :attention
            将数据状态标记为 RELEASED，并清除 payload 以释放内存
            注意：元数据会被保留以便审计（直到系统重启）
        
        :args
            data_id (str): 要释放的数据 ID
            
        :raises
            KeyError: ID 不存在
        '''
        with self._lock:
            if data_id not in self._storage:
                raise KeyError(f"Data ID not found: {data_id}")
            
            item = self._storage[data_id]
            
            if item.status == DataStatus.RELEASED:
                logger.warning(f"Attempted to release already released data: {data_id}")
                return

            # 显式释放 payload 引用并从存储中删除，防止无界增长
            item.payload = None
            item.status = DataStatus.RELEASED
            del self._storage[data_id]
            
            logger.debug(f"Data released: {data_id}")

    def list_ids(self) -> List[str]:
        '''
        :brief 列出所有已存储的数据 ID（包括已释放的）
        
        :returns
            List[str]: ID 列表
        '''
        with self._lock:
            return list(self._storage.keys())

if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
    
    logger.info("--- System Booting ---")
    buffer = DataBuffer()
    
    # 1. 模拟相机驱动写入图像
    class CameraDriver:
        def __init__(self, buf: DataBuffer):
            self.buf = buf
            
        def capture_frame(self):
            # 模拟一个大图像数据 (这里用字符串代替)
            frame_data = "IMAGE_PAYLOAD_BYTES_Rx8923..." 
            meta = {"source": "cam_front", "width": 1920, "height": 1080}
            
            did = self.buf.put(frame_data, meta)
            logger.info(f"[Camera] Captured frame. ID: {did}")
            return did

    # 2. 模拟算法模块处理
    class ObjectDetector:
        def __init__(self, buf: DataBuffer):
            self.buf = buf
            
        def process(self, did: str):
            if self.buf.exists(did):
                data = self.buf.get(did)
                meta = self.buf.get_metadata(did)
                logger.info(f"[Detector] Processing {did} from {meta['source']}...")
                # 处理完毕后释放
                self.buf.release(did)
                logger.info(f"[Detector] Released {did}")
            else:
                logger.info(f"[Detector] Data {did} not available!")

    # 3. 运行流程
    cam = CameraDriver(buffer)
    detector = ObjectDetector(buffer)
    
    # 产生数据
    frame_id = cam.capture_frame()
    
    # 消费数据
    detector.process(frame_id)
    
    # 4. 验证释放后的行为
    logger.info("\n--- Verification ---")
    try:
        buffer.get(frame_id)
    except RuntimeError as e:
        logger.info(f"Expected Error: {e}")
        
    # 元数据仍可访问
    meta_after = buffer.get_metadata(frame_id)
    logger.info(f"Metadata retained: {meta_after}")
