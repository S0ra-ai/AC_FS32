'''
:brief 视觉信息融合组件
:desc 负责处理视觉数据，提取特征，并与激光雷达数据融合，增强障碍物检测可靠性
'''

import logging
import time
import numpy as np
from typing import Dict, Any, List
import sys
import os
import cv2

# 确保能导入核心模块
from pathlib import Path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel
from .events import VisionFrameEvent, ObstacleDetectedEvent, FusionResultEvent
from .states import (
    KEY_VISION_ENABLED, KEY_VISION_STATUS, KEY_VISION_LAST_FRAME,
    KEY_FUSION_ENABLED, KEY_FUSION_STATUS, KEY_FUSION_LAST_RESULT, KEY_FUSION_CONFIDENCE,
    STATUS_RUNNING, STATUS_IDLE, STATUS_ERROR, OBSTACLE_TYPE_STATIC, OBSTACLE_TYPE_DYNAMIC, OBSTACLE_TYPE_UNKNOWN
)


logger = logging.getLogger(__name__)


class VisualFusion:
    '''
    :brief 视觉信息融合组件
    :desc 负责处理视觉数据，提取特征，并与激光雷达数据融合，增强障碍物检测可靠性
    '''
    
    def __init__(self, event_bus: EventBus, state_store: StateStore, data_buffer: DataBuffer, vision_stream: StreamChannel):
        '''
        :brief 初始化视觉信息融合组件
        
        :args
            event_bus: 事件总线实例
            state_store: 状态存储实例
            data_buffer: 数据缓冲区实例
            vision_stream: 视觉数据流通道
        '''
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.vision_stream = vision_stream
        
        # 组件状态
        self.enabled = False
        self.running = False
        
        # 视觉障碍物检测
        self.visual_obstacles = []
        self.last_vision_timestamp = 0.0
        
        # 激光雷达障碍物检测
        self.lidar_obstacles = []
        self.last_lidar_timestamp = 0.0
        
        # 融合结果
        self.fusion_results = []
        self.last_fusion_timestamp = 0.0
        
        # 传感器校准参数
        self.camera_intrinsics = np.array([
            [800.0, 0.0, 320.0],  # fx, 0, cx
            [0.0, 800.0, 240.0],  # 0, fy, cy
            [0.0, 0.0, 1.0]       # 0, 0, 1
        ])
        
        self.lidar_to_camera_extrinsic = {
            'rotation': np.eye(3),  # 旋转矩阵
            'translation': np.array([0.2, 0.0, 0.5])  # 平移向量 (x, y, z)
        }
        
        # 配置参数
        self.config = {
            'fusion_method': 'confidence_weighted',  # 融合方法
            'vision_detection_threshold': 0.5,  # 视觉检测阈值
            'lidar_detection_threshold': 0.7,  # 激光雷达检测阈值
            'time_sync_threshold': 0.1,  # 时间同步阈值（秒）
            'feature_matching_threshold': 0.3,  # 特征匹配阈值
            'fusion_rate': 1.0  # 融合更新频率（Hz）
        }
        
        # 订阅相关事件
        self.vision_stream.subscribe(self._on_vision_frame)
        self.event_bus.subscribe(ObstacleDetectedEvent, self._on_lidar_obstacles)
        
        # 初始化状态
        self.state_store.set(KEY_VISION_ENABLED, False)
        self.state_store.set(KEY_VISION_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_VISION_LAST_FRAME, None)
        self.state_store.set(KEY_FUSION_ENABLED, False)
        self.state_store.set(KEY_FUSION_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_FUSION_LAST_RESULT, None)
        self.state_store.set(KEY_FUSION_CONFIDENCE, 0.0)
        
        # 上次融合时间
        self.last_fusion_time = 0.0
        
        logger.info("VisualFusion component initialized")
    
    def enable(self) -> None:
        '''
        :brief 启用视觉信息融合组件
        '''
        self.enabled = True
        self.running = True
        self.state_store.set(KEY_VISION_ENABLED, True)
        self.state_store.set(KEY_VISION_STATUS, STATUS_RUNNING)
        self.state_store.set(KEY_FUSION_ENABLED, True)
        self.state_store.set(KEY_FUSION_STATUS, STATUS_RUNNING)
        logger.info("VisualFusion component enabled")
    
    def disable(self) -> None:
        '''
        :brief 禁用视觉信息融合组件
        '''
        self.enabled = False
        self.running = False
        self.state_store.set(KEY_VISION_ENABLED, False)
        self.state_store.set(KEY_VISION_STATUS, STATUS_IDLE)
        self.state_store.set(KEY_FUSION_ENABLED, False)
        self.state_store.set(KEY_FUSION_STATUS, STATUS_IDLE)
        
        # 清空数据
        self.visual_obstacles.clear()
        self.lidar_obstacles.clear()
        self.fusion_results.clear()
        
        logger.info("VisualFusion component disabled")
    
    def update_config(self, config: Dict[str, Any]) -> None:
        '''
        :brief 更新组件配置
        
        :args
            config: 新的配置参数
        '''
        self.config.update(config)
        logger.debug(f"VisualFusion config updated: {config}")
    
    def update_calibration(self, camera_intrinsics: np.ndarray, lidar_to_camera: Dict[str, Any]) -> None:
        '''
        :brief 更新传感器校准参数
        
        :args
            camera_intrinsics: 相机内参矩阵
            lidar_to_camera: 激光雷达到相机的外参（旋转和平移）
        '''
        if camera_intrinsics is not None:
            self.camera_intrinsics = camera_intrinsics
        
        if lidar_to_camera is not None:
            if 'rotation' in lidar_to_camera:
                self.lidar_to_camera_extrinsic['rotation'] = lidar_to_camera['rotation']
            if 'translation' in lidar_to_camera:
                self.lidar_to_camera_extrinsic['translation'] = lidar_to_camera['translation']
        
        logger.info("VisualFusion calibration parameters updated")
    
    def _on_vision_frame(self, frame_data: Any) -> None:
        '''
        :brief 处理视觉数据流
        
        :args
            frame_data: 视觉帧数据
        '''
        if not self.enabled or not self.running:
            return
        
        try:
            current_time = time.time()
            
            # 1. 处理视觉帧
            image = frame_data.get('image', None)
            timestamp = frame_data.get('timestamp', current_time)
            frame_id = frame_data.get('frame_id', f"vision_{int(current_time * 1000)}")
            
            if image is None:
                logger.warning("Received empty vision frame")
                return
            
            # 2. 检测视觉障碍物
            visual_obstacles = self._detect_visual_obstacles(image)
            
            # 3. 存储视觉障碍物
            self.visual_obstacles = visual_obstacles
            self.last_vision_timestamp = timestamp
            
            # 4. 存储最后一帧
            frame_id = f"vision_frame_{int(timestamp * 1000)}"
            self.data_buffer.put(frame_id, {
                'image': image,
                'obstacles': visual_obstacles,
                'timestamp': timestamp
            })
            
            # 5. 更新状态
            self.state_store.set(KEY_VISION_LAST_FRAME, frame_id)
            
            # 6. 尝试融合（根据频率）
            if current_time - self.last_fusion_time > 1.0 / self.config['fusion_rate']:
                self._perform_fusion()
                self.last_fusion_time = current_time
                
        except Exception as e:
            logger.error(f"Error processing vision frame: {e}")
            self.state_store.set(KEY_VISION_STATUS, STATUS_ERROR)
    
    def _on_lidar_obstacles(self, event: ObstacleDetectedEvent) -> None:
        '''
        :brief 处理激光雷达障碍物检测事件
        
        :args
            event: 激光雷达障碍物检测事件
        '''
        if not self.enabled or not self.running:
            return
        
        try:
            # 存储激光雷达障碍物
            self.lidar_obstacles = event.obstacles
            self.last_lidar_timestamp = event.timestamp
            
        except Exception as e:
            logger.error(f"Error processing lidar obstacles: {e}")
    
    def _detect_visual_obstacles(self, image: np.ndarray) -> List[Dict[str, Any]]:
        '''
        :brief 检测视觉障碍物
        
        :args
            image: 输入图像
            
        :returns
            检测到的视觉障碍物列表
        '''
        obstacles = []
        
        # 转换为灰度图
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # 高斯模糊
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # 边缘检测
        edges = cv2.Canny(blurred, 50, 150)
        
        # 寻找轮廓
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # 分析轮廓
        for i, contour in enumerate(contours):
            # 计算轮廓面积
            area = cv2.contourArea(contour)
            
            # 过滤小轮廓
            if area < 500:  # 最小面积阈值
                continue
            
            # 计算边界框
            x, y, w, h = cv2.boundingRect(contour)
            
            # 计算中心坐标
            center_x = x + w // 2
            center_y = y + h // 2
            
            # 计算置信度（基于面积和形状）
            aspect_ratio = w / h if h > 0 else 1.0
            confidence = min(1.0, area / 10000.0)
            
            # 构建障碍物信息
            obstacle = {
                'id': f"visual_obstacle_{i}_{int(time.time() * 1000)}",
                'type': OBSTACLE_TYPE_UNKNOWN,
                'bounding_box': {'x': x, 'y': y, 'width': w, 'height': h},
                'center': [center_x, center_y],
                'confidence': confidence,
                'area': area,
                'aspect_ratio': aspect_ratio,
                'timestamp': time.time()
            }
            
            obstacles.append(obstacle)
        
        return obstacles
    
    def _perform_fusion(self) -> None:
        '''
        :brief 执行视觉与激光雷达数据融合
        '''
        if not self.visual_obstacles or not self.lidar_obstacles:
            logger.debug("Insufficient data for fusion")
            return
        
        # 检查时间同步
        time_diff = abs(self.last_vision_timestamp - self.last_lidar_timestamp)
        if time_diff > self.config['time_sync_threshold']:
            logger.debug(f"Data not time-synchronized (diff: {time_diff:.3f}s)")
            return
        
        try:
            current_time = time.time()
            fused_obstacles = []
            total_confidence = 0.0
            
            # 1. 将激光雷达点投影到相机图像
            lidar_points_in_camera = self._project_lidar_to_camera()
            
            # 2. 匹配视觉和激光雷达障碍物
            matches = self._match_obstacles(lidar_points_in_camera)
            
            # 3. 执行融合
            for lidar_idx, vision_idx in matches:
                lidar_obs = self.lidar_obstacles[lidar_idx]
                vision_obs = self.visual_obstacles[vision_idx]
                
                # 融合障碍物信息
                fused_obstacle = self._fuse_obstacle_info(lidar_obs, vision_obs)
                fused_obstacles.append(fused_obstacle)
                total_confidence += fused_obstacle['confidence']
            
            # 4. 添加未匹配的激光雷达障碍物（高置信度）
            matched_lidar_indices = set([m[0] for m in matches])
            for i, lidar_obs in enumerate(self.lidar_obstacles):
                if i not in matched_lidar_indices and lidar_obs['confidence'] > self.config['lidar_detection_threshold']:
                    fused_obstacles.append(lidar_obs)
                    total_confidence += lidar_obs['confidence']
            
            # 5. 添加未匹配的视觉障碍物（高置信度）
            matched_vision_indices = set([m[1] for m in matches])
            for i, vision_obs in enumerate(self.visual_obstacles):
                if i not in matched_vision_indices and vision_obs['confidence'] > self.config['vision_detection_threshold']:
                    # 转换视觉障碍物为3D坐标（需要深度信息）
                    # 这里简化处理，假设距离
                    depth = 3.0  # 假设深度
                    
                    # 将图像坐标转换为3D坐标
                    x, y = vision_obs['center']
                    
                    # 相机内参逆变换
                    x = (x - self.camera_intrinsics[0, 2]) / self.camera_intrinsics[0, 0]
                    y = (y - self.camera_intrinsics[1, 2]) / self.camera_intrinsics[1, 1]
                    
                    # 3D坐标
                    position = [x * depth, y * depth, depth]
                    
                    # 构建3D障碍物信息
                    fused_obs = {
                        'id': vision_obs['id'],
                        'type': OBSTACLE_TYPE_UNKNOWN,
                        'position': position,
                        'size': [0.5, 0.5, 0.5],  # 假设大小
                        'distance': depth,
                        'angle': np.arctan2(position[1], position[0]),
                        'confidence': vision_obs['confidence'] * 0.5,  # 降低视觉仅检测的置信度
                        'timestamp': current_time
                    }
                    
                    fused_obstacles.append(fused_obs)
                    total_confidence += fused_obs['confidence']
            
            # 6. 更新融合结果
            self.fusion_results = fused_obstacles
            self.last_fusion_timestamp = current_time
            
            # 7. 计算平均置信度
            avg_confidence = total_confidence / len(fused_obstacles) if fused_obstacles else 0.0
            
            # 8. 发布融合结果事件
            if fused_obstacles:
                self.event_bus.publish(FusionResultEvent(
                    source="VisualFusion",
                    fused_obstacles=fused_obstacles,
                    confidence=avg_confidence,
                    frame_id=f"fusion_{int(current_time * 1000)}"
                ))
                
                # 9. 更新状态
                self.state_store.set(KEY_FUSION_LAST_RESULT, fused_obstacles)
                self.state_store.set(KEY_FUSION_CONFIDENCE, avg_confidence)
                
        except Exception as e:
            logger.error(f"Error performing fusion: {e}")
            self.state_store.set(KEY_FUSION_STATUS, STATUS_ERROR)
    
    def _project_lidar_to_camera(self) -> List[Dict[str, Any]]:
        '''
        :brief 将激光雷达点投影到相机图像
        
        :returns
            投影后的点列表
        '''
        points_in_camera = []
        
        for obstacle in self.lidar_obstacles:
            lidar_point = np.array(obstacle['position'])
            
            # 应用外参变换
            R = self.lidar_to_camera_extrinsic['rotation']
            t = self.lidar_to_camera_extrinsic['translation']
            
            # 旋转并平移
            camera_point = R @ lidar_point + t
            
            # 应用内参投影
            if camera_point[2] > 0:  # 确保点在相机前方
                u = (self.camera_intrinsics[0, 0] * camera_point[0] / camera_point[2]) + self.camera_intrinsics[0, 2]
                v = (self.camera_intrinsics[1, 1] * camera_point[1] / camera_point[2]) + self.camera_intrinsics[1, 2]
                
                points_in_camera.append({
                    'lidar_obstacle': obstacle,
                    'camera_point': [u, v, camera_point[2]],
                    'lidar_point': lidar_point.tolist()
                })
        
        return points_in_camera
    
    def _match_obstacles(self, lidar_points_in_camera: List[Dict[str, Any]]) -> List[tuple]:
        '''
        :brief 匹配视觉和激光雷达障碍物
        
        :args
            lidar_points_in_camera: 相机图像中的激光雷达点
            
        :returns
            匹配结果列表（激光雷达索引，视觉索引）
        '''
        matches = []
        
        for lidar_idx, proj_data in enumerate(lidar_points_in_camera):
            u, v, _ = proj_data['camera_point']
            
            # 查找最接近的视觉障碍物
            min_distance = float('inf')
            best_vision_idx = -1
            
            for vision_idx, vision_obs in enumerate(self.visual_obstacles):
                bbox = vision_obs['bounding_box']
                vision_center = np.array(vision_obs['center'])
                
                # 检查点是否在视觉障碍物边界框内
                if bbox['x'] <= u <= bbox['x'] + bbox['width'] and \
                   bbox['y'] <= v <= bbox['y'] + bbox['height']:
                    
                    # 计算距离
                    distance = np.linalg.norm(np.array([u, v]) - vision_center)
                    
                    if distance < min_distance and distance < self.config['feature_matching_threshold'] * max(bbox['width'], bbox['height']):
                        min_distance = distance
                        best_vision_idx = vision_idx
            
            if best_vision_idx != -1:
                matches.append((lidar_idx, best_vision_idx))
        
        return matches
    
    def _fuse_obstacle_info(self, lidar_obs: Dict[str, Any], vision_obs: Dict[str, Any]) -> Dict[str, Any]:
        '''
        :brief 融合单个障碍物信息
        
        :args
            lidar_obs: 激光雷达障碍物信息
            vision_obs: 视觉障碍物信息
            
        :returns
            融合后的障碍物信息
        '''
        fused = {
            'id': f"fused_{lidar_obs['id']}_{vision_obs['id']}",
            'timestamp': max(lidar_obs['timestamp'], vision_obs['timestamp'])
        }
        
        # 融合障碍物类型
        if lidar_obs['type'] != OBSTACLE_TYPE_UNKNOWN:
            fused['type'] = lidar_obs['type']
        elif vision_obs['type'] != OBSTACLE_TYPE_UNKNOWN:
            fused['type'] = vision_obs['type']
        else:
            fused['type'] = OBSTACLE_TYPE_UNKNOWN
        
        # 融合位置（激光雷达更准确）
        fused['position'] = lidar_obs['position']
        
        # 融合大小
        if 'size' in lidar_obs and 'size' in vision_obs:
            # 取两者的平均值
            fused['size'] = np.mean([lidar_obs['size'], vision_obs['size']], axis=0).tolist()
        elif 'size' in lidar_obs:
            fused['size'] = lidar_obs['size']
        else:
            fused['size'] = [0.5, 0.5, 0.5]  # 默认大小
        
        # 融合距离和角度（激光雷达更准确）
        fused['distance'] = lidar_obs['distance']
        fused['angle'] = lidar_obs['angle']
        
        # 置信度加权融合
        if self.config['fusion_method'] == 'confidence_weighted':
            total_confidence = lidar_obs['confidence'] + vision_obs['confidence']
            if total_confidence > 0:
                fused['confidence'] = (lidar_obs['confidence'] ** 2 + vision_obs['confidence'] ** 2) / total_confidence
            else:
                fused['confidence'] = 0.0
        else:
            # 简单平均
            fused['confidence'] = (lidar_obs['confidence'] + vision_obs['confidence']) / 2.0
        
        # 添加视觉边界框信息
        if 'bounding_box' in vision_obs:
            fused['visual_bounding_box'] = vision_obs['bounding_box']
        
        return fused
    
    def get_fusion_results(self) -> List[Dict[str, Any]]:
        '''
        :brief 获取融合结果
        
        :returns
            融合后的障碍物列表
        '''
        return self.fusion_results
    
    def shutdown(self) -> None:
        '''
        :brief 关闭组件，释放资源
        '''
        self.disable()
        self.vision_stream.unsubscribe(self._on_vision_frame)
        logger.info("VisualFusion component shutdown")
