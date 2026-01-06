'''
:brief 激光雷达感知组件
:desc 负责接收激光雷达数据，进行预处理和障碍物检测
'''

import logging
import time
import numpy as np
from typing import Dict, Any, List
import sys
import os

# 确保能导入核心模块
from pathlib import Path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel
from .events import LidarScanEvent, ObstacleDetectedEvent
from .states import (
    KEY_LIDAR_ENABLED, KEY_LIDAR_STATUS, KEY_LIDAR_CONFIG, KEY_LIDAR_LAST_SCAN,
    STATUS_RUNNING, STATUS_IDLE, STATUS_ERROR, OBSTACLE_TYPE_STATIC, OBSTACLE_TYPE_DYNAMIC, OBSTACLE_TYPE_UNKNOWN
)


logger = logging.getLogger(__name__)


class LidarPerception:
    '''
    :brief 激光雷达感知组件
    :desc 负责接收激光雷达数据，进行预处理和障碍物检测
    '''
    
    def __init__(self, event_bus: EventBus, state_store: StateStore, data_buffer: DataBuffer, lidar_stream: StreamChannel, config: Dict[str, Any] = None):
        '''
        :brief 初始化激光雷达感知组件
        
        :args
            event_bus: 事件总线实例
            state_store: 状态存储实例
            data_buffer: 数据缓冲区实例
            lidar_stream: 激光雷达数据流通道
            config: 配置参数
        '''
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.lidar_stream = lidar_stream
        self.obstacles = []
        # 组件状态
        self.enabled = False
        self.running = False
        
        # 配置参数
        self.config = {
            'min_distance': 0.1,  # 最小有效距离 (m)
            'max_distance': 10.0,  # 最大有效距离 (m)
            'angle_min': -np.pi,  # 最小角度 (rad)
            'angle_max': np.pi,  # 最大角度 (rad)
            'angle_increment': 0.0174533,  # 角度增量 (rad/点)
            'obstacle_threshold': 0.3,  # 障碍物聚类阈值 (m)
            'min_obstacle_points': 5  # 最小障碍物点数量
        }
        
        # 更新配置
        if config:
            self.config.update(config)
        
        # 订阅激光雷达数据流
        self.lidar_stream.subscribe(self._on_lidar_data)
        
        # 初始化状态
        self.state_store.set(KEY_LIDAR_ENABLED, False)
        self.state_store.set(KEY_LIDAR_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_LIDAR_CONFIG, self.config)
        
        logger.info("LidarPerception component initialized")
    
    def enable(self) -> None:
        '''
        :brief 启用激光雷达感知组件
        '''
        self.enabled = True
        self.running = True
        self.state_store.set(KEY_LIDAR_ENABLED, True)
        self.state_store.set(KEY_LIDAR_STATUS, STATUS_RUNNING)
        logger.info("LidarPerception component enabled")
    
    def disable(self) -> None:
        '''
        :brief 禁用激光雷达感知组件
        '''
        self.enabled = False
        self.running = False
        self.state_store.set(KEY_LIDAR_ENABLED, False)
        self.state_store.set(KEY_LIDAR_STATUS, STATUS_IDLE)
        logger.info("LidarPerception component disabled")
    
    def update_config(self, config: Dict[str, Any]) -> None:
        '''
        :brief 更新组件配置
        
        :args
            config: 新的配置参数
        '''
        self.config.update(config)
        self.state_store.set(KEY_LIDAR_CONFIG, self.config)
        logger.debug(f"LidarPerception config updated: {config}")
    
    def _on_lidar_data(self, data: Any) -> None:
        '''
        :brief 处理激光雷达数据流
        
        :args
            data: 激光雷达数据帧
        '''
        if not self.enabled or not self.running:
            return
        
        try:
            # 1. 数据预处理
            processed_data = self._preprocess_data(data)
            
            # 2. 存储原始数据到DataBuffer
            scan_id = f"lidar_scan_{int(time.time() * 1000)}"
            self.data_buffer.put(scan_id, {
                'raw_data': data,
                'processed_data': processed_data,
                'timestamp': time.time()
            })
            
            # 3. 更新状态
            self.state_store.set(KEY_LIDAR_LAST_SCAN, scan_id)
            
            # 4. 发布扫描事件
            self.event_bus.publish(LidarScanEvent(
                source="LidarPerception",
                scan_data=processed_data,
                frame_id=scan_id
            ))
            
            # 5. 障碍物检测
            obstacles = self._detect_obstacles(processed_data)
            
            # 6. 更新当前障碍物列表
            self.obstacles = obstacles
            
            # 7. 发布障碍物检测事件
            if obstacles:
                self.event_bus.publish(ObstacleDetectedEvent(
                    source="LidarPerception",
                    obstacles=obstacles,
                    frame_id=scan_id
                ))
                
        except Exception as e:
            logger.error(f"Error processing lidar data: {e}")
            self.state_store.set(KEY_LIDAR_STATUS, STATUS_ERROR)
    
    def _preprocess_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        '''
        :brief 预处理激光雷达原始数据
        
        :args
            raw_data: 原始激光雷达数据
            
        :returns
            预处理后的激光雷达数据
        '''
        # 提取距离和角度数据
        # 支持'distances'和'ranges'两种字段名，提高兼容性
        ranges = np.array(raw_data.get('ranges', raw_data.get('distances', [])))
        angles = np.linspace(
            self.config['angle_min'],
            self.config['angle_max'],
            len(ranges),
            endpoint=False
        )
        
        # 1. 过滤无效数据
        valid_indices = np.where(
            (ranges >= self.config['min_distance']) & 
            (ranges <= self.config['max_distance'])
        )[0]
        
        filtered_ranges = ranges[valid_indices]
        filtered_angles = angles[valid_indices]
        
        # 2. 转换为笛卡尔坐标系
        x = filtered_ranges * np.cos(filtered_angles)
        y = filtered_ranges * np.sin(filtered_angles)
        
        # 3. 去除异常点（统计滤波）
        if len(x) > 0:
            mean_x, std_x = np.mean(x), np.std(x)
            mean_y, std_y = np.mean(y), np.std(y)
            
            outlier_indices = np.where(
                (np.abs(x - mean_x) > 3 * std_x) | 
                (np.abs(y - mean_y) > 3 * std_y)
            )[0]
            
            if len(outlier_indices) > 0:
                x = np.delete(x, outlier_indices)
                y = np.delete(y, outlier_indices)
                filtered_ranges = np.delete(filtered_ranges, outlier_indices)
                filtered_angles = np.delete(filtered_angles, outlier_indices)
        
        # 构建点云数据
        point_cloud = np.column_stack((x, y, np.zeros_like(x))) if len(x) > 0 else np.empty((0, 3))
        
        return {
            'ranges': filtered_ranges.tolist(),
            'angles': filtered_angles.tolist(),
            'point_cloud': point_cloud.tolist(),
            'timestamp': raw_data.get('timestamp', time.time()),
            'frame_id': raw_data.get('frame_id', f"lidar_{int(time.time() * 1000)}")
        }
    
    def _detect_obstacles(self, processed_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        '''
        :brief 基于预处理后的激光雷达数据检测障碍物
        
        :args
            processed_data: 预处理后的激光雷达数据
            
        :returns
            检测到的障碍物列表
        '''
        point_cloud = np.array(processed_data.get('point_cloud', []))
        if len(point_cloud) < self.config['min_obstacle_points']:
            return []
        
        obstacles = []
        
        # 1. 基于距离聚类检测障碍物
        # 简单的欧几里得距离聚类
        clusters = []
        visited = np.zeros(len(point_cloud), dtype=bool)
        
        for i in range(len(point_cloud)):
            if not visited[i]:
                cluster = [i]
                visited[i] = True
                
                # 广度优先搜索
                queue = [i]
                while queue:
                    current = queue.pop(0)
                    for j in range(len(point_cloud)):
                        if not visited[j]:
                            distance = np.linalg.norm(point_cloud[current] - point_cloud[j])
                            if distance < self.config['obstacle_threshold']:
                                visited[j] = True
                                cluster.append(j)
                                queue.append(j)
                
                clusters.append(cluster)
        
        # 2. 处理每个聚类，提取障碍物信息
        for cluster_idx, cluster in enumerate(clusters):
            if len(cluster) < self.config['min_obstacle_points']:
                continue
            
            cluster_points = point_cloud[cluster]
            
            # 计算障碍物中心
            center = np.mean(cluster_points, axis=0)
            
            # 计算障碍物边界
            min_point = np.min(cluster_points, axis=0)
            max_point = np.max(cluster_points, axis=0)
            size = max_point - min_point
            
            # 计算距离和角度
            distance = np.linalg.norm(center[:2])
            angle = np.arctan2(center[1], center[0])
            
            # 构建障碍物信息
            obstacle = {
                'id': f"obstacle_{processed_data['frame_id']}_{cluster_idx}",
                'type': OBSTACLE_TYPE_UNKNOWN,  # 默认未知类型，后续可通过融合更新
                'position': center.tolist(),
                'size': size.tolist(),
                'distance': float(distance),
                'angle': float(angle),
                'points_count': len(cluster),
                'confidence': 0.8,  # 激光雷达检测置信度
                'timestamp': processed_data['timestamp']
            }
            
            obstacles.append(obstacle)
        
        return obstacles
    
    def get_last_scan(self) -> Dict[str, Any]:
        '''
        :brief 获取最近一次扫描数据
        
        :returns
            最近一次扫描数据
        '''
        scan_id = self.state_store.get(KEY_LIDAR_LAST_SCAN)
        if scan_id:
            return self.data_buffer.get(scan_id)
        return None
    
    def shutdown(self) -> None:
        '''
        :brief 关闭组件，释放资源
        '''
        self.disable()
        self.lidar_stream.unsubscribe(self._on_lidar_data)
        logger.info("LidarPerception component shutdown")
