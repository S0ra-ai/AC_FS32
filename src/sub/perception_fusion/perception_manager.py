'''
:brief 感知层管理器
:desc 整合所有感知组件，提供统一的接口和管理功能
'''

import logging
import time
import sys
import os
from typing import Dict, Any, List

# 确保能导入核心模块
from pathlib import Path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel

from .lidar_perception import LidarPerception
from .slam_based_mapping import SLAMBasedMapping
from .dynamic_obstacle_layer import DynamicObstacleLayer
from .visual_fusion import VisualFusion
from .events import (
    LidarScanEvent, ObstacleDetectedEvent, FusionResultEvent,
    EnvironmentMapUpdatedEvent, ObstacleLayerUpdatedEvent
)
from .states import (
    KEY_LIDAR_ENABLED, KEY_LIDAR_STATUS, KEY_LIDAR_LAST_SCAN,
    KEY_MAP_ENABLED, KEY_MAP_STATUS, KEY_MAP_LAST_UPDATE,
    KEY_OBSTACLE_LAYER_ENABLED, KEY_OBSTACLE_LAYER_STATUS, KEY_OBSTACLE_LAYER_COUNT,
    KEY_VISION_ENABLED, KEY_VISION_STATUS, KEY_VISION_LAST_FRAME,
    KEY_FUSION_ENABLED, KEY_FUSION_STATUS, KEY_FUSION_LAST_RESULT, KEY_FUSION_CONFIDENCE,
    STATUS_RUNNING, STATUS_IDLE, STATUS_ERROR
)

logger = logging.getLogger(__name__)


class PerceptionManager:
    '''
    :brief 感知层管理器
    :desc 整合所有感知组件，提供统一的接口和管理功能
    '''
    
    def __init__(self, config: Dict[str, Any] = None):
        '''
        :brief 初始化感知层管理器
        
        :args
            config: 配置参数
        '''
        # 初始化核心组件
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        
        # 创建数据流通道
        self.lidar_stream = StreamChannel(name="lidar_stream", maxsize=100)
        self.vision_stream = StreamChannel(name="vision_stream", maxsize=100)
        
        # 组件实例
        self.lidar_perception = None
        self.slam_mapping = None
        self.dynamic_obstacle_layer = None
        self.visual_fusion = None
        
        # 组件状态
        self.enabled = False
        self.running = False
        
        # 配置参数
        self.config = {
            "lidar": {
                "scan_rate": 10.0,
                "min_distance": 0.2,
                "max_distance": 50.0,
                "cluster_tolerance": 0.3,
                "min_cluster_size": 3
            },
            "slam": {
                "map_resolution": 0.1,
                "map_size": (500, 500),
                "feature_extraction_threshold": 0.1,
                "update_rate": 5.0
            },
            "obstacle_layer": {
                "update_rate": 10.0,
                "max_obstacle_lifetime": 2.0,
                "safety_margin": 0.5,
                "dynamic_threshold": 0.2
            },
            "fusion": {
                "fusion_method": "confidence_weighted",
                "time_sync_threshold": 0.1,
                "fusion_rate": 10.0
            },
            "camera_intrinsics": {
                "fx": 800.0,
                "fy": 800.0,
                "cx": 320.0,
                "cy": 240.0
            },
            "lidar_to_camera_extrinsic": {
                "rotation": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0],
                "translation": [0.2, 0.0, 0.5]
            }
        }
        
        # 更新配置
        if config:
            self.config.update(config)
        
        # 初始化组件
        self._initialize_components()
        
        # 初始化状态
        self._initialize_states()
        
        logger.info("PerceptionManager initialized")
    
    def _initialize_components(self):
        '''
        :brief 初始化所有感知组件
        '''
        # 激光雷达感知组件
        self.lidar_perception = LidarPerception(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
            lidar_stream=self.lidar_stream,
            config=self.config["lidar"]
        )
        
        # SLAM环境建模组件
        self.slam_mapping = SLAMBasedMapping(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
            config=self.config["slam"]
        )
        
        # 动态避障层组件
        self.dynamic_obstacle_layer = DynamicObstacleLayer(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
            config=self.config["obstacle_layer"]
        )
        
        # 视觉信息融合组件
        self.visual_fusion = VisualFusion(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
            vision_stream=self.vision_stream
        )
        
        # 更新传感器校准参数
        import numpy as np
        camera_intrinsics = np.array([
            [self.config["camera_intrinsics"]["fx"], 0.0, self.config["camera_intrinsics"]["cx"]],
            [0.0, self.config["camera_intrinsics"]["fy"], self.config["camera_intrinsics"]["cy"]],
            [0.0, 0.0, 1.0]
        ])
        
        rotation = np.array(self.config["lidar_to_camera_extrinsic"]["rotation"]).reshape(3, 3)
        translation = np.array(self.config["lidar_to_camera_extrinsic"]["translation"])
        
        self.visual_fusion.update_calibration(
            camera_intrinsics=camera_intrinsics,
            lidar_to_camera={"rotation": rotation, "translation": translation}
        )
    
    def _initialize_states(self):
        '''
        :brief 初始化所有状态
        '''
        # 激光雷达状态
        self.state_store.set(KEY_LIDAR_ENABLED, False)
        self.state_store.set(KEY_LIDAR_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_LIDAR_LAST_SCAN, None)
        
        # 地图状态
        self.state_store.set(KEY_MAP_ENABLED, False)
        self.state_store.set(KEY_MAP_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_MAP_LAST_UPDATE, None)
        
        # 避障层状态
        self.state_store.set(KEY_OBSTACLE_LAYER_ENABLED, False)
        self.state_store.set(KEY_OBSTACLE_LAYER_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_OBSTACLE_LAYER_COUNT, 0)
        
        # 视觉状态
        self.state_store.set(KEY_VISION_ENABLED, False)
        self.state_store.set(KEY_VISION_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_VISION_LAST_FRAME, None)
        
        # 融合状态
        self.state_store.set(KEY_FUSION_ENABLED, False)
        self.state_store.set(KEY_FUSION_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_FUSION_LAST_RESULT, None)
        self.state_store.set(KEY_FUSION_CONFIDENCE, 0.0)
    
    def enable(self):
        '''
        :brief 启用所有感知组件
        '''
        if self.enabled:
            logger.warning("PerceptionManager is already enabled")
            return
        
        logger.info("Enabling PerceptionManager...")
        
        # 启用各个组件
        self.lidar_perception.enable()
        self.slam_mapping.enable()
        self.dynamic_obstacle_layer.enable()
        self.visual_fusion.enable()
        
        self.enabled = True
        self.running = True
        
        logger.info("PerceptionManager enabled")
    
    def disable(self):
        '''
        :brief 禁用所有感知组件
        '''
        if not self.enabled:
            logger.warning("PerceptionManager is already disabled")
            return
        
        logger.info("Disabling PerceptionManager...")
        
        # 禁用各个组件
        self.visual_fusion.disable()
        self.dynamic_obstacle_layer.disable()
        self.slam_mapping.disable()
        self.lidar_perception.disable()
        
        self.enabled = False
        self.running = False
        
        logger.info("PerceptionManager disabled")
    
    def update_config(self, config: Dict[str, Any]):
        '''
        :brief 更新配置参数
        
        :args
            config: 新的配置参数
        '''
        logger.info(f"Updating PerceptionManager config: {config}")
        
        # 更新全局配置
        self.config.update(config)
        
        # 更新各个组件的配置
        if "lidar" in config:
            self.lidar_perception.update_config(config["lidar"])
        
        if "slam" in config:
            self.slam_mapping.update_config(config["slam"])
        
        if "obstacle_layer" in config:
            self.dynamic_obstacle_layer.update_config(config["obstacle_layer"])
        
        if "fusion" in config:
            self.visual_fusion.update_config(config["fusion"])
        
        # 更新传感器校准参数
        if "camera_intrinsics" in config or "lidar_to_camera_extrinsic" in config:
            import numpy as np
            
            camera_intrinsics = None
            if "camera_intrinsics" in config:
                camera_intrinsics = np.array([
                    [config["camera_intrinsics"]["fx"], 0.0, config["camera_intrinsics"]["cx"]],
                    [0.0, config["camera_intrinsics"]["fy"], config["camera_intrinsics"]["cy"]],
                    [0.0, 0.0, 1.0]
                ])
            
            lidar_to_camera = None
            if "lidar_to_camera_extrinsic" in config:
                rotation = np.array(config["lidar_to_camera_extrinsic"]["rotation"]).reshape(3, 3)
                translation = np.array(config["lidar_to_camera_extrinsic"]["translation"])
                lidar_to_camera = {"rotation": rotation, "translation": translation}
            
            self.visual_fusion.update_calibration(camera_intrinsics, lidar_to_camera)
    
    def get_state(self) -> Dict[str, Any]:
        '''
        :brief 获取当前感知层状态
        
        :returns
            当前状态信息
        '''
        return {
            "enabled": self.enabled,
            "running": self.running,
            "lidar": {
                "enabled": self.state_store.get(KEY_LIDAR_ENABLED),
                "status": self.state_store.get(KEY_LIDAR_STATUS),
                "last_scan": self.state_store.get(KEY_LIDAR_LAST_SCAN)
            },
            "map": {
                "enabled": self.state_store.get(KEY_MAP_ENABLED),
                "status": self.state_store.get(KEY_MAP_STATUS),
                "last_update": self.state_store.get(KEY_MAP_LAST_UPDATE)
            },
            "obstacle_layer": {
                "enabled": self.state_store.get(KEY_OBSTACLE_LAYER_ENABLED),
                "status": self.state_store.get(KEY_OBSTACLE_LAYER_STATUS),
                "count": self.state_store.get(KEY_OBSTACLE_LAYER_COUNT)
            },
            "vision": {
                "enabled": self.state_store.get(KEY_VISION_ENABLED),
                "status": self.state_store.get(KEY_VISION_STATUS),
                "last_frame": self.state_store.get(KEY_VISION_LAST_FRAME)
            },
            "fusion": {
                "enabled": self.state_store.get(KEY_FUSION_ENABLED),
                "status": self.state_store.get(KEY_FUSION_STATUS),
                "last_result": self.state_store.get(KEY_FUSION_LAST_RESULT),
                "confidence": self.state_store.get(KEY_FUSION_CONFIDENCE)
            }
        }
    
    def get_obstacles(self) -> List[Dict[str, Any]]:
        '''
        :brief 获取当前检测到的障碍物列表
        
        :returns
            障碍物列表
        '''
        if self.visual_fusion and self.visual_fusion.fusion_results:
            return self.visual_fusion.fusion_results
        elif self.lidar_perception and self.lidar_perception.obstacles:
            return self.lidar_perception.obstacles
        else:
            return []
    
    def get_map(self) -> Dict[str, Any]:
        '''
        :brief 获取当前地图信息
        
        :returns
            地图信息
        '''
        if self.slam_mapping:
            return self.slam_mapping.get_map_info()
        else:
            return {}
    
    def get_obstacle_layer(self) -> Dict[str, Any]:
        '''
        :brief 获取当前避障层信息
        
        :returns
            避障层信息
        '''
        if self.dynamic_obstacle_layer:
            return self.dynamic_obstacle_layer.get_layer_info()
        else:
            return {}
    
    def shutdown(self):
        '''
        :brief 关闭感知层管理器，释放资源
        '''
        logger.info("Shutting down PerceptionManager...")
        
        # 禁用所有组件
        self.disable()
        
        # 关闭各个组件
        if self.visual_fusion:
            self.visual_fusion.shutdown()
        
        if self.dynamic_obstacle_layer:
            self.dynamic_obstacle_layer.shutdown()
        
        if self.slam_mapping:
            self.slam_mapping.shutdown()
        
        if self.lidar_perception:
            self.lidar_perception.shutdown()
        
        logger.info("PerceptionManager shutdown complete")


# 单例模式
_perception_manager_instance = None

def get_perception_manager(config: Dict[str, Any] = None) -> PerceptionManager:
    '''
    :brief 获取感知层管理器单例实例
    
    :args
        config: 配置参数
        
    :returns
        感知层管理器实例
    '''
    global _perception_manager_instance
    
    if _perception_manager_instance is None:
        _perception_manager_instance = PerceptionManager(config)
    elif config:
        _perception_manager_instance.update_config(config)
    
    return _perception_manager_instance


def shutdown_perception_manager():
    '''
    :brief 关闭感知层管理器单例实例
    '''
    global _perception_manager_instance
    
    if _perception_manager_instance is not None:
        _perception_manager_instance.shutdown()
        _perception_manager_instance = None
