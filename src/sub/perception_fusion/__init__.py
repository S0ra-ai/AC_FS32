'''
:brief 感知融合模块
:desc 负责维护实时动态避障层，跟踪障碍物状态，提供避障信息

:author slt
:date 2026/01/10
:version 1.0.0
:history
    1.0.0 - 2026/01/10
        :brief 初始版本
'''

import logging
import time
import numpy as np
from typing import Dict, Any, List
import sys
import os
from collections import OrderedDict

# 确保能导入核心模块
from pathlib import Path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from .events import ObstacleDetectedEvent, EnvironmentMapUpdatedEvent, ObstacleLayerUpdatedEvent
from .states import (
    KEY_OBSTACLE_LAYER_ENABLED, KEY_OBSTACLE_LAYER_LAST_UPDATE, KEY_OBSTACLE_LAYER_COUNT,
    STATUS_RUNNING, STATUS_IDLE, STATUS_ERROR, OBSTACLE_TYPE_STATIC, OBSTACLE_TYPE_DYNAMIC
)


logger = logging.getLogger(__name__)


class DynamicObstacleLayer:
    '''
    :brief 动态避障层组件
    :desc 负责维护实时动态避障层，跟踪障碍物状态，提供避障信息
    '''
    
    def __init__(self, event_bus: EventBus, state_store: StateStore, data_buffer: DataBuffer, config: Dict[str, Any] = None):
        '''
        :brief 初始化动态避障层组件
        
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
        
        # 障碍物跟踪
        self.tracked_obstacles = OrderedDict()  # 有序字典，便于管理
        self.obstacles = self.tracked_obstacles  # 为了测试兼容性
        self.obstacle_history = {}  # 障碍物历史轨迹
        
        # 配置参数
        self.config = {
            'obstacle_lifetime': 5.0,  # 障碍物最长生命周期（秒）
            'track_update_threshold': 0.5,  # 跟踪更新阈值（米）
            'dynamic_threshold': 0.2,  # 动态障碍物判定阈值（米/秒）
            'max_tracked_obstacles': 50,  # 最大跟踪障碍物数量
            'layer_update_rate': 1.0,  # 避障层更新频率（Hz）
            'safety_margin': 0.3  # 安全距离余量（米）
        }
        
        # 更新配置
        if config:
            self.config.update(config)
        
        # 避障层地图
        self.obstacle_layer = {
            'resolution': 0.1,  # 10cm分辨率
            'width': 100,  # 地图宽度（像素）
            'height': 100,  # 地图高度（像素）
            'origin': [-5.0, -5.0],  # 地图原点（米）
            'data': np.zeros((100, 100), dtype=np.int8),  # 0: 无障碍物, 1: 静态, 2: 动态
            'timestamp': time.time()
        }
        
        # 订阅相关事件
        self.event_bus.subscribe(ObstacleDetectedEvent, self._on_obstacle_detected)
        self.event_bus.subscribe(EnvironmentMapUpdatedEvent, self._on_map_updated)
        
        # 初始化状态
        self.state_store.set(KEY_OBSTACLE_LAYER_ENABLED, False)
        self.state_store.set(KEY_OBSTACLE_LAYER_COUNT, 0)
        self.state_store.set(KEY_OBSTACLE_LAYER_LAST_UPDATE, 0.0)
        
        # 上次更新时间
        self.last_layer_update_time = 0.0
        
        logger.info("DynamicObstacleLayer component initialized")
    
    def enable(self) -> None:
        '''
        :brief 启用动态避障层组件
        '''
        self.enabled = True
        self.running = True
        self.state_store.set(KEY_OBSTACLE_LAYER_ENABLED, True)
        logger.info("DynamicObstacleLayer component enabled")
    
    def disable(self) -> None:
        '''
        :brief 禁用动态避障层组件
        '''
        self.enabled = False
        self.running = False
        self.state_store.set(KEY_OBSTACLE_LAYER_ENABLED, False)
        
        # 清空跟踪的障碍物
        self.tracked_obstacles.clear()
        self.obstacle_history.clear()
        
        # 清空避障层
        self.obstacle_layer['data'] = np.zeros((self.obstacle_layer['height'], self.obstacle_layer['width']), dtype=np.int8)
        
        logger.info("DynamicObstacleLayer component disabled")
    
    def update_config(self, config: Dict[str, Any]) -> None:
        '''
        :brief 更新组件配置
        
        :args
            config: 新的配置参数
        '''
        self.config.update(config)
        logger.debug(f"DynamicObstacleLayer config updated: {config}")
    
    def _on_obstacle_detected(self, event: ObstacleDetectedEvent) -> None:
        '''
        :brief 处理障碍物检测事件
        
        :args
            event: 障碍物检测事件
        '''
        if not self.enabled or not self.running:
            return
        
        try:
            detected_obstacles = event.obstacles
            current_time = time.time()
            
            # 1. 更新障碍物跟踪
            self._update_obstacle_tracking(detected_obstacles, current_time)
            
            # 2. 清理过期障碍物
            self._cleanup_obstacles(current_time)
            
            # 3. 更新避障层（根据更新频率）
            if current_time - self.last_layer_update_time > 1.0 / self.config['layer_update_rate']:
                self._update_obstacle_layer(current_time)
                self.last_layer_update_time = current_time
                
                # 4. 发布避障层更新事件
                self.event_bus.publish(ObstacleLayerUpdatedEvent(
                    source="DynamicObstacleLayer",
                    obstacle_layer=self.obstacle_layer,
                    layer_id="dynamic_obstacle_layer"
                ))
                
                # 5. 更新状态
                self.state_store.set(KEY_OBSTACLE_LAYER_LAST_UPDATE, current_time)
                self.state_store.set(KEY_OBSTACLE_LAYER_COUNT, len(self.tracked_obstacles))
                
        except Exception as e:
            logger.error(f"Error processing obstacle detected event: {e}")
    
    def _on_map_updated(self, event: EnvironmentMapUpdatedEvent) -> None:
        '''
        :brief 处理环境地图更新事件
        
        :args
            event: 环境地图更新事件
        '''
        if not self.enabled or not self.running:
            return
        
        try:
            map_data = event.map_data
            
            # 更新避障层配置以匹配环境地图
            if map_data['type'] == '2d_occupancy':
                self.obstacle_layer['resolution'] = map_data['resolution']
                self.obstacle_layer['width'] = map_data['width']
                self.obstacle_layer['height'] = map_data['height']
                self.obstacle_layer['origin'] = map_data['origin']
                
                # 重置避障层数据
                self.obstacle_layer['data'] = np.zeros((map_data['height'], map_data['width']), dtype=np.int8)
                
                logger.debug("Obstacle layer configuration updated from environment map")
                
        except Exception as e:
            logger.error(f"Error processing map updated event: {e}")
    
    def _update_obstacle_tracking(self, detected_obstacles: List[Dict[str, Any]], current_time: float) -> None:
        '''
        :brief 更新障碍物跟踪
        
        :args
            detected_obstacles: 检测到的障碍物列表
            current_time: 当前时间
        '''
        tracked_obstacle_ids = list(self.tracked_obstacles.keys())
        detected_obstacle_indices = list(range(len(detected_obstacles)))
        
        # 1. 匹配已检测障碍物与跟踪的障碍物
        while tracked_obstacle_ids and detected_obstacle_indices:
            best_match = None
            min_distance = float('inf')
            best_track_idx = -1
            best_detect_idx = -1
            
            # 寻找最佳匹配
            for track_idx, track_id in enumerate(tracked_obstacle_ids):
                tracked_pos = np.array(self.tracked_obstacles[track_id]['position'])
                
                for detect_idx in detected_obstacle_indices:
                    detected_pos = np.array(detected_obstacles[detect_idx]['position'])
                    distance = np.linalg.norm(tracked_pos - detected_pos)
                    
                    if distance < min_distance and distance < self.config['track_update_threshold']:
                        min_distance = distance
                        best_track_idx = track_idx
                        best_detect_idx = detect_idx
                        best_match = (track_id, detect_idx)
            
            if best_match:
                track_id, detect_idx = best_match
                
                # 更新跟踪的障碍物
                self._update_tracked_obstacle(track_id, detected_obstacles[detect_idx], current_time)
                
                # 从列表中移除已匹配的项
                tracked_obstacle_ids.pop(best_track_idx)
                detected_obstacle_indices.remove(detect_idx)
            else:
                break
        
        # 2. 添加新检测到的障碍物
        for detect_idx in detected_obstacle_indices:
            if len(self.tracked_obstacles) < self.config['max_tracked_obstacles']:
                self._add_new_obstacle(detected_obstacles[detect_idx], current_time)
        
    def _update_tracked_obstacle(self, track_id: str, obstacle: Dict[str, Any], current_time: float) -> None:
        '''
        :brief 更新跟踪的障碍物
        
        :args
            track_id: 跟踪ID
            obstacle: 障碍物信息
            current_time: 当前时间
        '''
        tracked_obstacle = self.tracked_obstacles[track_id]
        
        # 更新障碍物信息
        tracked_obstacle['last_seen'] = current_time
        tracked_obstacle['confidence'] = obstacle['confidence']
        
        # 计算速度和加速度
        if 'position_history' in tracked_obstacle and len(tracked_obstacle['position_history']) >= 2:
            # 获取历史位置和时间
            prev_pos = np.array(tracked_obstacle['position_history'][-1]['position'])
            prev_time = tracked_obstacle['position_history'][-1]['timestamp']
            current_pos = np.array(obstacle['position'])
            
            # 计算时间差
            dt = current_time - prev_time
            if dt > 0.01:  # 确保时间差有效
                # 计算速度
                velocity = (current_pos - prev_pos) / dt
                
                # 更新速度
                tracked_obstacle['velocity'] = velocity.tolist()
                
                # 计算加速度（如果有足够的历史数据）
                if 'velocity_history' in tracked_obstacle and len(tracked_obstacle['velocity_history']) >= 2:
                    prev_vel = np.array(tracked_obstacle['velocity_history'][-1])
                    acceleration = (velocity - prev_vel) / dt
                    tracked_obstacle['acceleration'] = acceleration.tolist()
                    tracked_obstacle['velocity_history'].append(velocity.tolist())
                else:
                    tracked_obstacle['velocity_history'] = [velocity.tolist()]
                    tracked_obstacle['acceleration'] = [0.0, 0.0, 0.0]
            
            # 判定障碍物类型（静态/动态）
            speed = np.linalg.norm(tracked_obstacle['velocity'])
            if speed > self.config['dynamic_threshold']:
                tracked_obstacle['type'] = OBSTACLE_TYPE_DYNAMIC
            else:
                tracked_obstacle['type'] = OBSTACLE_TYPE_STATIC
        
        # 更新位置历史
        if 'position_history' not in tracked_obstacle:
            tracked_obstacle['position_history'] = []
        
        tracked_obstacle['position_history'].append({
            'position': obstacle['position'],
            'timestamp': current_time
        })
        
        # 限制历史记录长度
        if len(tracked_obstacle['position_history']) > 10:
            tracked_obstacle['position_history'] = tracked_obstacle['position_history'][-10:]
        
        # 更新当前位置
        tracked_obstacle['position'] = obstacle['position']
        
        # 移动到有序字典末尾（最近活跃）
        self.tracked_obstacles.move_to_end(track_id)
    
    def _add_new_obstacle(self, obstacle: Dict[str, Any], current_time: float) -> None:
        '''
        :brief 添加新的障碍物
        
        :args
            obstacle: 障碍物信息
            current_time: 当前时间
        '''
        # 生成唯一ID
        track_id = f"track_{int(current_time * 1000)}_{np.random.randint(1000)}"
        
        # 初始化跟踪信息
        tracked_obstacle = {
            'id': track_id,
            'original_id': obstacle['id'],
            'type': obstacle.get('type', OBSTACLE_TYPE_STATIC),  # 添加默认类型
            'position': obstacle['position'],
            'size': obstacle.get('size', [0.5, 0.5, 0.5]),  # 添加默认大小
            'distance': obstacle['distance'],
            'angle': obstacle['angle'],
            'confidence': obstacle.get('confidence', 0.9),  # 添加默认置信度
            'velocity': [0.0, 0.0, 0.0],
            'acceleration': [0.0, 0.0, 0.0],
            'first_seen': current_time,
            'last_seen': current_time,
            'position_history': [{
                'position': obstacle['position'],
                'timestamp': current_time
            }],
            'velocity_history': []
        }
        
        # 添加到跟踪列表
        self.tracked_obstacles[track_id] = tracked_obstacle
        
        # 添加到历史记录
        self.obstacle_history[track_id] = tracked_obstacle
        
        logger.debug(f"Added new tracked obstacle: {track_id}")
    
    def _cleanup_obstacles(self, current_time: float) -> None:
        '''
        :brief 清理过期障碍物
        
        :args
            current_time: 当前时间
        '''
        expired_ids = []
        
        # 找出过期的障碍物
        for track_id, obstacle in list(self.tracked_obstacles.items()):
            if current_time - obstacle['last_seen'] > self.config['obstacle_lifetime']:
                expired_ids.append(track_id)
        
        # 移除过期障碍物
        for track_id in expired_ids:
            if track_id in self.tracked_obstacles:
                del self.tracked_obstacles[track_id]
                logger.debug(f"Removed expired obstacle: {track_id}")
    
    def _update_obstacle_layer(self, current_time: float) -> None:
        '''
        :brief 更新避障层
        
        :args
            current_time: 当前时间
        '''
        # 重置避障层
        self.obstacle_layer['data'].fill(0)
        
        # 添加所有跟踪的障碍物到避障层
        for obstacle in self.tracked_obstacles.values():
            self._add_obstacle_to_layer(obstacle)
        
        # 更新时间戳
        self.obstacle_layer['timestamp'] = current_time
    
    def _add_obstacle_to_layer(self, obstacle: Dict[str, Any]) -> None:
        '''
        :brief 将障碍物添加到避障层
        
        :args
            obstacle: 障碍物信息
        '''
        resolution = self.obstacle_layer['resolution']
        width = self.obstacle_layer['width']
        height = self.obstacle_layer['height']
        origin = self.obstacle_layer['origin']
        grid = self.obstacle_layer['data']
        
        # 获取障碍物信息
        pos = np.array(obstacle['position'])
        size = np.array(obstacle['size'])
        obstacle_type = obstacle['type']
        
        # 计算障碍物边界（带安全余量）
        half_size = size / 2 + self.config['safety_margin']
        min_x = pos[0] - half_size[0]
        max_x = pos[0] + half_size[0]
        min_y = pos[1] - half_size[1]
        max_y = pos[1] + half_size[1]
        
        # 转换为栅格坐标
        min_grid_x = max(0, int((min_x - origin[0]) / resolution))
        max_grid_x = min(width, int((max_x - origin[0]) / resolution) + 1)
        min_grid_y = max(0, int((min_y - origin[1]) / resolution))
        max_grid_y = min(height, int((max_y - origin[1]) / resolution) + 1)
        
        # 标记障碍物区域
        if min_grid_x < max_grid_x and min_grid_y < max_grid_y:
            # 根据障碍物类型设置栅格值
            grid_value = 2 if obstacle_type == OBSTACLE_TYPE_DYNAMIC else 1
            grid[min_grid_y:max_grid_y, min_grid_x:max_grid_x] = grid_value
    
    def get_obstacle_layer(self) -> Dict[str, Any]:
        '''
        :brief 获取当前避障层
        
        :returns
            当前避障层数据
        '''
        return self.obstacle_layer
    
    def get_tracked_obstacles(self) -> Dict[str, Any]:
        '''
        :brief 获取跟踪的障碍物
        
        :returns
            跟踪的障碍物字典
        '''
        return self.tracked_obstacles
    
    def get_layer_info(self) -> Dict[str, Any]:
        '''
        :brief 获取避障层信息
        
        :returns
            包含避障层信息的字典，包括障碍物列表和数量
        '''
        return {
            'obstacles': list(self.tracked_obstacles.values()),
            'count': len(self.tracked_obstacles)
        }
    
    def shutdown(self) -> None:
        '''
        :brief 关闭组件，释放资源
        '''
        self.disable()
        logger.info("DynamicObstacleLayer component shutdown")
