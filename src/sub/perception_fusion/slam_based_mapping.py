'''
:brief 基于SLAM的环境建模组件
:desc 负责本地地图管理、环境特征提取和地图更新
'''

import logging
import time
import numpy as np
from typing import Dict, Any, List
import sys
import os
import json
import uuid

# 确保能导入核心模块
from pathlib import Path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from .events import LidarScanEvent, EnvironmentMapUpdatedEvent
from .states import (
    KEY_MAP_ENABLED, KEY_MAP_STATUS, KEY_MAP_LAST_UPDATE, KEY_MAP_CURRENT_ID,
    STATUS_RUNNING, STATUS_IDLE, STATUS_ERROR, MAP_TYPE_2D_OCCUPANCY, MAP_TYPE_3D_POINT_CLOUD
)


logger = logging.getLogger(__name__)


class SLAMBasedMapping:
    '''
    :brief 基于SLAM的环境建模组件
    :desc 负责本地地图管理、环境特征提取和地图更新
    '''
    
    def __init__(self, event_bus: EventBus, state_store: StateStore, data_buffer: DataBuffer, config: Dict[str, Any] = None):
        '''
        :brief 初始化SLAM环境建模组件
        
        :args
            event_bus: 事件总线实例
            state_store: 状态存储实例
            data_buffer: 数据缓冲区实例
            config: 配置参数
        '''
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        
        # 组件状态
        self.enabled = False
        self.running = False
        
        # 地图数据
        self.current_map_id = None
        self.local_maps = {}
        
        # 配置参数
        self.config = {
            'feature_extraction_type': 'corner',  # 特征提取类型
            'map_update_rate': 0.5,  # 地图更新频率 (Hz)
            'local_map_size': 10.0,  # 局部地图大小 (m)
            'max_feature_points': 500,  # 最大特征点数量
            'feature_threshold': 0.1,  # 特征提取阈值
            'resolution': 0.05,  # 5cm分辨率
            'width': 500,  # 地图宽度（像素）
            'height': 500,  # 地图高度（像素）
            'origin': [-5.0, -5.0]  # 地图原点（米）
        }
        
        # 更新配置
        if config:
            # 处理map_size参数
            if 'map_size' in config:
                self.config['width'], self.config['height'] = config['map_size']
                # 移除map_size，避免与width/height重复
                del config['map_size']
            self.config.update(config)
        
        # 初始化地图数据
        self.current_map = {
            'type': MAP_TYPE_2D_OCCUPANCY,
            'resolution': self.config['resolution'],
            'width': self.config['width'],
            'height': self.config['height'],
            'origin': self.config['origin'],
            'data': np.zeros((self.config['height'], self.config['width']), dtype=np.int8),  # 0: 未知, 1: 自由, 2: 占用
            'timestamp': time.time()
        }
        
        # 用于测试的occupancy_grid属性
        self.occupancy_grid = self.current_map['data']
        
        # 订阅激光雷达扫描事件
        self.event_bus.subscribe(LidarScanEvent, self._on_lidar_scan)
        
        # 订阅障碍物检测事件
        from .events import ObstacleDetectedEvent
        self.event_bus.subscribe(ObstacleDetectedEvent, self._on_obstacle_detected)
        
        # 初始化状态
        self.state_store.set(KEY_MAP_ENABLED, False)
        self.state_store.set(KEY_MAP_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_MAP_CURRENT_ID, None)
        self.state_store.set(KEY_MAP_LAST_UPDATE, 0.0)
        
        # 上次地图更新时间
        self.last_map_update_time = 0.0
        
        logger.info("SLAMBasedMapping component initialized")
    
    def enable(self) -> None:
        '''
        :brief 启用SLAM环境建模组件
        '''
        self.enabled = True
        self.running = True
        self.state_store.set(KEY_MAP_ENABLED, True)
        self.state_store.set(KEY_MAP_STATUS, STATUS_RUNNING)
        
        # 创建新地图
        self._create_new_map()
        
        logger.info("SLAMBasedMapping component enabled")
    
    def disable(self) -> None:
        '''
        :brief 禁用SLAM环境建模组件
        '''
        self.enabled = False
        self.running = False
        self.state_store.set(KEY_MAP_ENABLED, False)
        self.state_store.set(KEY_MAP_STATUS, STATUS_IDLE)
        logger.info("SLAMBasedMapping component disabled")
    
    def update_config(self, config: Dict[str, Any]) -> None:
        '''
        :brief 更新组件配置
        
        :args
            config: 新的配置参数
        '''
        self.config.update(config)
        logger.debug(f"SLAMBasedMapping config updated: {config}")
    
    def _create_new_map(self) -> None:
        '''
        :brief 创建新的地图实例
        '''
        self.current_map_id = str(uuid.uuid4())
        self.current_map = {
            'id': self.current_map_id,
            'type': MAP_TYPE_2D_OCCUPANCY,
            'resolution': self.config['resolution'],
            'width': self.config['width'],
            'height': self.config['height'],
            'origin': self.config['origin'],
            'data': np.zeros((self.config['height'], self.config['width']), dtype=np.int8),
            'timestamp': time.time(),
            'features': [],
            'keyframes': []
        }
        
        self.local_maps[self.current_map_id] = self.current_map
        self.state_store.set(KEY_MAP_CURRENT_ID, self.current_map_id)
        logger.info(f"Created new map: {self.current_map_id}")
    
    def _on_lidar_scan(self, event: LidarScanEvent) -> None:
        '''
        :brief 处理激光雷达扫描事件
        
        :args
            event: 激光雷达扫描事件
        '''
        if not self.enabled or not self.running:
            return
        
        try:
            scan_data = event.scan_data
            
            # 1. 提取环境特征
            features = self._extract_features(scan_data)
            
            # 2. 更新本地地图（根据更新频率）
            current_time = time.time()
            if current_time - self.last_map_update_time > 1.0 / self.config['map_update_rate']:
                self._update_local_map(scan_data, features)
                self.last_map_update_time = current_time
                
                # 3. 发布地图更新事件
                self.event_bus.publish(EnvironmentMapUpdatedEvent(
                    source="SLAMBasedMapping",
                    map_data=self.current_map,
                    map_id=self.current_map_id
                ))
                
                # 4. 更新状态
                self.state_store.set(KEY_MAP_LAST_UPDATE, current_time)
                
        except Exception as e:
            logger.error(f"Error processing lidar scan for mapping: {e}")
            self.state_store.set(KEY_MAP_STATUS, STATUS_ERROR)
    
    def _extract_features(self, scan_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        '''
        :brief 从激光雷达扫描数据中提取环境特征
        
        :args
            scan_data: 预处理后的激光雷达数据
            
        :returns
            提取的环境特征列表
        '''
        point_cloud = np.array(scan_data.get('point_cloud', []))
        if len(point_cloud) == 0:
            return []
        
        features = []
        
        # 1. 提取角点特征（基于曲率分析）
        if self.config['feature_extraction_type'] == 'corner':
            ranges = np.array(scan_data['ranges'])
            angles = np.array(scan_data['angles'])
            
            # 计算曲率
            curvatures = self._compute_curvature(ranges)
            
            # 筛选高曲率点作为角点特征
            feature_indices = np.where(np.abs(curvatures) > self.config['feature_threshold'])[0]
            
            # 限制特征点数量
            if len(feature_indices) > self.config['max_feature_points']:
                # 选择曲率最大的前N个点
                sorted_indices = np.argsort(np.abs(curvatures[feature_indices]))[::-1]
                feature_indices = feature_indices[sorted_indices[:self.config['max_feature_points']]]
            
            # 构建特征点
            for idx in feature_indices:
                feature = {
                    'type': 'corner',
                    'position': [float(point_cloud[idx][0]), float(point_cloud[idx][1]), float(point_cloud[idx][2])],
                    'angle': float(angles[idx]),
                    'distance': float(ranges[idx]),
                    'curvature': float(curvatures[idx]),
                    'timestamp': scan_data['timestamp']
                }
                features.append(feature)
        
        # 2. 提取平面特征（可选，可根据需要扩展）
        # 这里可以添加平面特征提取算法
        
        return features
    
    def _compute_curvature(self, ranges: np.ndarray) -> np.ndarray:
        '''
        :brief 计算激光雷达扫描数据的曲率
        
        :args
            ranges: 距离数据数组
            
        :returns
            曲率数组
        '''
        if len(ranges) < 3:
            return np.zeros_like(ranges)
        
        # 计算相邻点之间的差异
        diff = np.diff(ranges)
        
        # 使用二阶差分近似曲率
        curvature = np.zeros_like(ranges)
        curvature[1:-1] = np.abs(diff[1:] - diff[:-1]) / (ranges[1:-1] + 1e-6)
        
        return curvature
    
    def _update_local_map(self, scan_data: Dict[str, Any], features: List[Dict[str, Any]]) -> None:
        '''
        :brief 更新本地地图
        
        :args
            scan_data: 预处理后的激光雷达数据
            features: 提取的环境特征
        '''
        point_cloud = np.array(scan_data.get('point_cloud', []))
        if len(point_cloud) == 0:
            return
        
        # 更新2D占据栅格地图
        if self.current_map['type'] == MAP_TYPE_2D_OCCUPANCY:
            self._update_occupancy_grid(point_cloud)
        
        # 添加特征点到地图
        self.current_map['features'].extend(features[:10])  # 限制每次添加的特征点数量
        if len(self.current_map['features']) > 1000:
            # 保留最近的特征点
            self.current_map['features'] = self.current_map['features'][-1000:]
        
        # 更新地图时间戳
        self.current_map['timestamp'] = time.time()
        
        # 保存关键帧（可选）
        if len(features) > self.config['max_feature_points'] // 2:
            keyframe = {
                'scan_id': scan_data['frame_id'],
                'timestamp': scan_data['timestamp'],
                'features': features,
                'pose': {'x': 0.0, 'y': 0.0, 'theta': 0.0}  # 占位，实际应来自定位系统
            }
            self.current_map['keyframes'].append(keyframe)
            if len(self.current_map['keyframes']) > 100:
                self.current_map['keyframes'] = self.current_map['keyframes'][-100:]
    
    def _update_occupancy_grid(self, point_cloud: np.ndarray) -> None:
        '''
        :brief 更新2D占据栅格地图
        
        :args
            point_cloud: 点云数据
        '''
        resolution = self.current_map['resolution']
        width = self.current_map['width']
        height = self.current_map['height']
        origin = self.current_map['origin']
        grid = self.current_map['data']
        
        # 将点云转换为栅格坐标
        grid_x = ((point_cloud[:, 0] - origin[0]) / resolution).astype(int)
        grid_y = ((point_cloud[:, 1] - origin[1]) / resolution).astype(int)
        
        # 过滤掉超出地图范围的点
        valid_indices = np.where(
            (grid_x >= 0) & (grid_x < width) & 
            (grid_y >= 0) & (grid_y < height)
        )[0]
        
        valid_grid_x = grid_x[valid_indices]
        valid_grid_y = grid_y[valid_indices]
        
        # 更新占据栅格
        for x, y in zip(valid_grid_x, valid_grid_y):
            # 标记为占用
            grid[y, x] = 2  # 2: 占用
            
            # 标记周围点为自由空间（简单的射线追踪）
            # 从原点到当前点的射线
            start_x, start_y = int(-origin[0] / resolution), int(-origin[1] / resolution)
            self._draw_free_space(grid, start_x, start_y, x, y)
    
    def _draw_free_space(self, grid: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> None:
        '''
        :brief 使用Bresenham算法在栅格上绘制自由空间
        
        :args
            grid: 栅格地图
            x0, y0: 起点坐标
            x1, y1: 终点坐标
        '''
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        
        x, y = x0, y0
        
        while x != x1 or y != y1:
            # 标记为自由空间（如果是未知）
            if 0 <= x < grid.shape[1] and 0 <= y < grid.shape[0]:
                if grid[y, x] == 0:  # 0: 未知
                    grid[y, x] = 1  # 1: 自由
            
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy
    
    def get_current_map(self) -> Dict[str, Any]:
        '''
        :brief 获取当前地图
        
        :returns
            当前地图数据
        '''
        return self.current_map
    
    def save_map(self, file_path: str) -> bool:
        '''
        :brief 保存地图到文件
        
        :args
            file_path: 地图文件路径
            
        :returns
            保存成功返回True，否则返回False
        '''
        try:
            # 转换numpy数组为列表以便JSON序列化
            map_data = self.current_map.copy()
            if isinstance(map_data['data'], np.ndarray):
                map_data['data'] = map_data['data'].tolist()
            
            with open(file_path, 'w') as f:
                json.dump(map_data, f, indent=2)
            
            logger.info(f"Map saved to {file_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to save map: {e}")
            return False
    
    def load_map(self, file_path: str) -> bool:
        '''
        :brief 从文件加载地图
        
        :args
            file_path: 地图文件路径
            
        :returns
            加载成功返回True，否则返回False
        '''
        try:
            with open(file_path, 'r') as f:
                map_data = json.load(f)
            
            # 转换列表为numpy数组
            if isinstance(map_data['data'], list):
                map_data['data'] = np.array(map_data['data'], dtype=np.int8)
            
            # 更新当前地图
            self.current_map = map_data
            self.current_map_id = map_data.get('id', str(uuid.uuid4()))
            self.local_maps[self.current_map_id] = self.current_map
            
            # 更新状态
            self.state_store.set(KEY_MAP_CURRENT_ID, self.current_map_id)
            
            logger.info(f"Map loaded from {file_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to load map: {e}")
            return False
    
    def _on_obstacle_detected(self, event) -> None:
        '''
        :brief 处理障碍物检测事件
        
        :args
            event: 障碍物检测事件
        '''
        if not self.enabled or not self.running:
            return
        
        try:
            obstacles = event.obstacles
            
            # 更新地图中的障碍物
            for obstacle in obstacles:
                # 将障碍物位置转换为地图坐标
                pos = obstacle['position']
                map_x = int((pos[0] - self.config['origin'][0]) / self.config['resolution'])
                map_y = int((pos[1] - self.config['origin'][1]) / self.config['resolution'])
                
                # 确保坐标在地图范围内
                if 0 <= map_x < self.config['width'] and 0 <= map_y < self.config['height']:
                    # 将地图中的对应位置标记为占用（2）
                    self.current_map['data'][map_y][map_x] = 2
            
            # 发布地图更新事件
            from .events import EnvironmentMapUpdatedEvent
            self.event_bus.publish(EnvironmentMapUpdatedEvent(
                source="SLAMBasedMapping",
                map_data=self.current_map,
                map_id=self.current_map_id
            ))
            
        except Exception as e:
            logger.error(f"Error processing obstacle detected event: {e}")
    
    def shutdown(self) -> None:
        '''
        :brief 关闭组件，释放资源
        '''
        self.disable()
        logger.info("SLAMBasedMapping component shutdown")
    
    def get_map_info(self) -> Dict[str, Any]:
        '''
        :brief 获取地图信息
        
        :returns
            包含地图信息的字典，包括occupancy_grid和resolution
        '''
        return {
            'occupancy_grid': self.current_map['data'],
            'resolution': self.current_map['resolution']
        }
