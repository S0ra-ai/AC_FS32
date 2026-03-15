'''
:brief 感知融合模块摄像头集成测试
:desc 使用OpenCV获取真实摄像头数据，测试视觉避障和障碍物融合功能

:author slt
:date 2026/01/10
:version 1.0.0
:history
    1.0.0 - 2026/01/10
        :brief 初始版本
'''
import sys
import os
import time
import threading
from typing import Any
import numpy as np
import cv2
import logging
from pathlib import Path

# 配置日志
logging.basicConfig(
    level=logging.DEBUG,  # 设置日志级别为DEBUG
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',  # 日志格式
    stream=sys.stdout  # 输出到控制台
)

# 确保能导入核心模块和当前模块
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.hal.hal_win.video import Camera, VideoDeviceManager
from sub.perception_fusion import DynamicObstacleLayer
from sub.perception_fusion.events import (
    LidarScanEvent, ObstacleDetectedEvent, 
    VisionFrameEvent, FusionResultEvent
)
from sub.perception_fusion.states import (
    KEY_LIDAR_STATUS, KEY_LIDAR_LAST_SCAN,
    KEY_VISION_STATUS, KEY_VISION_LAST_FRAME,
    KEY_FUSION_STATUS, KEY_FUSION_LAST_RESULT
)


class CameraIntegrationTester:
    '''
    :brief 摄像头集成测试器
    '''
    
    def __init__(self, camera_id=0):
        self.camera_id = camera_id # 摄像头ID，默认0为内置摄像头
        self.camera = None # 新的Camera类实例
        self.running = False # 测试运行状态，默认False
        self.frame_count = 0 # 已处理帧数
        
        # 初始化核心组件
        self.event_bus = EventBus() 
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        
        # 动态避障层配置
        self.config = {
            "max_tracked_obstacles": 20, # 最大跟踪障碍物数量
            "track_update_threshold": 0.5, # 跟踪更新阈值
            "track_lost_threshold": 2.0, # 跟踪丢失阈值
            "obstacle_lifetime": 3.0, # 障碍物生命周期
            "safety_margin": 0.2, # 安全边距
            "layer_update_rate": 0.5  # 降低更新频率到0.5Hz
        }
        
        # 创建动态避障层实例
        self.obstacle_layer = DynamicObstacleLayer(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
            config=self.config
        )
        
        # 订阅测试相关事件
        self._subscribe_events() 
        
        # 视觉障碍物检测器
        self.vision_detector = VisionObstacleDetector()
        # 当前帧检测到的障碍物
        self.current_obstacles = []
    
    def _subscribe_events(self):
        '''
        :brief 订阅测试事件
        '''
        self.event_bus.subscribe(ObstacleDetectedEvent, self._on_obstacle_detected)
        # self.event_bus.subscribe(FusionResultEvent, self._on_fusion_result)
    
    def _on_obstacle_detected(self, event):
        '''
        :brief 障碍物检测事件处理
        '''
        print(f"[ObstacleDetector] 检测到 {len(event.obstacles)} 个障碍物")
    
    def _on_fusion_result(self, event):
        '''
        :brief 融合结果事件处理
        '''
        fused_count = len(event.fused_obstacles)
        print(f"[Fusion] 融合结果: {fused_count} 个障碍物，置信度: {event.confidence:.2f}")
    
    def start(self):
        '''
        :brief 启动测试
        '''
        try:
            # 使用新的Camera类打开摄像头
            self.camera = Camera(self.camera_id, width=640, height=480, fps=10)
            if not self.camera.open():
                print(f"无法打开摄像头 {self.camera_id}")
                return False
            
            self.running = True
            
            # 启用动态避障层
            self.obstacle_layer.enable()
            
            print(f"摄像头 {self.camera_id} 打开成功")
            print("按 'q' 键退出测试")
            
            return True
            
        except Exception as e:
            print(f"启动测试失败: {e}")
            return False
    
    def run(self):
        '''
        :brief 运行测试
        '''
        if not self.start():
            return
        
        try:
            while self.running:
                ret, frame = self.camera.read()
                if not ret:
                    print("读取摄像头帧失败")
                    break
                
                self.frame_count += 1
                
                # 处理摄像头帧
                self._process_frame(frame)
                
                # 显示结果
                self._show_frame(frame)
                
                # 检查退出并控制处理速度
                key = cv2.waitKey(50)  # 增加到50毫秒的等待时间
                if key == ord('q') or key == 27:
                    self.running = False
                    break
                    
        finally:
            self.stop()
    
    def _process_frame(self, frame):
        '''
        :brief 处理摄像头帧
        '''
        current_time = time.time()
        
        # 创建视觉帧事件并发布
        vision_event = VisionFrameEvent(
            image_data=frame,
            frame_id=f"vision_{self.frame_count}",
            timestamp=current_time
        )
        self.event_bus.publish(vision_event)
        
        # 使用视觉检测器检测障碍物
        obstacles = self.vision_detector.detect_obstacles(frame)
        
        # 保存当前帧检测到的障碍物
        self.current_obstacles = obstacles
        
        # 如果检测到障碍物，发布障碍物检测事件
        if obstacles:
            obstacle_event = ObstacleDetectedEvent(
                obstacles=obstacles,
                frame_id=f"obstacle_{self.frame_count}",
                timestamp=current_time
            )
            self.event_bus.publish(obstacle_event)
        
        # 每隔10帧输出状态信息
        if self.frame_count % 10 == 0:
            self._print_state_info()
    
    def _print_state_info(self):
        '''
        :brief 输出状态信息
        '''
        lidar_status = self.state_store.get(KEY_LIDAR_STATUS, "idle")
        vision_status = self.state_store.get(KEY_VISION_STATUS, "idle")
        fusion_status = self.state_store.get(KEY_FUSION_STATUS, "idle")
        
        obstacle_count = self.obstacle_layer.get_layer_info()['count']
        
        print(f"\n=== 帧 {self.frame_count} 状态信息 ===")
        # print(f"激光雷达状态: {lidar_status}")
        print(f"视觉处理状态: {vision_status}")
        # print(f"融合处理状态: {fusion_status}")
        print(f"跟踪障碍物数量: {obstacle_count}")
    
    def _show_frame(self, frame):
        '''
        :brief 显示处理后的帧
        '''
        # 在图像上绘制测试信息
        info_text = [
            f"Frame: {self.frame_count}",
            f"Press 'q' to quit",
            f"Obstacles: {self.obstacle_layer.get_layer_info()['count']}"
        ]
        
        y = 30
        for i, text in enumerate(info_text):
            cv2.putText(
                frame, 
                text, 
                (10, y + i * 30), 
                cv2.FONT_HERSHEY_SIMPLEX, 
                0.7, 
                (0, 255, 0), 
                2
            )
        
        # 绘制检测到的障碍物边框
        for obstacle in self.current_obstacles:
            if 'bounding_box' in obstacle:
                x, y, w, h = obstacle['bounding_box']
                # 绘制绿色矩形边框
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                
                # 显示障碍物ID
                obstacle_id = obstacle['id']
                cv2.putText(
                    frame, 
                    obstacle_id, 
                    (x, y - 10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    0.5, 
                    (0, 255, 0), 
                    1
                )
        
        # 显示图像
        cv2.imshow('Perception Fusion Camera Test', frame)
    
    def stop(self):
        '''
        :brief 停止测试
        '''
        self.running = False
        
        # 关闭动态避障层
        if hasattr(self, 'obstacle_layer'):
            self.obstacle_layer.disable()
        
        # 关闭摄像头
        if hasattr(self, 'camera') and self.camera is not None:
            self.camera.close()
        
        # 关闭所有窗口
        cv2.destroyAllWindows()
        
        print(f"测试结束，共处理 {self.frame_count} 帧")


class VisionObstacleDetector:
    '''
    :brief 视觉障碍物检测器
    '''
    
    def __init__(self):
        self.obstacle_counter = 0
    
    def detect_obstacles(self, frame):
        '''
        :brief 从图像中检测障碍物
        :param frame: 图像帧
        :return: 障碍物列表
        '''
        obstacles = []
        
        # 简单的障碍物检测：使用边缘检测和轮廓分析
        # 转换为灰度图
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # 高斯模糊
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # 边缘检测
        edges = cv2.Canny(blurred, 50, 150)
        
        # 查找轮廓
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # 筛选轮廓
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 500 and area < 10000:
                # 计算边界框
                x, y, w, h = cv2.boundingRect(contour)
                
                # 计算位置（归一化到0-1范围）
                height, width = frame.shape[:2]
                normalized_x = (x + w/2) / width
                normalized_y = (y + h/2) / height
                
                # 创建障碍物信息
                obstacle = {
                    "id": f"vision_obs_{self.obstacle_counter}",
                    "position": [normalized_x * 4 - 2, normalized_y * 4 - 2, 0.0],  # 映射到-2到2范围
                    "size": [w/width * 2, h/height * 2, 0.5],
                    "type": "unknown",
                    "distance": 1.0 + normalized_x * 2,  # 模拟距离
                    "angle": np.arctan2(normalized_y - 0.5, normalized_x - 0.5),
                    "confidence": 0.7 + (area / 10000) * 0.2,
                    "bounding_box": [x, y, w, h]  # 添加边界框信息
                }
                
                obstacles.append(obstacle)
                self.obstacle_counter += 1
        
        return obstacles


if __name__ == "__main__":
    try:
        # 检查OpenCV是否安装
        import cv2
    except ImportError:
        print("Error: OpenCV not installed. Please install it with 'pip install opencv-python'")
        sys.exit(1)
    
    # 列出所有可用的摄像头设备
    print("正在检测可用的摄像头设备...")
    devices = VideoDeviceManager.list_devices()
    
    if not devices:
        print("未找到任何可用的摄像头设备")
        sys.exit(1)
    
    # 显示可用设备
    print("可用的摄像头设备:")
    for i, device in enumerate[Dict[str, Any]](devices):
        print(f"{i}: {device['name']} (ID: {device['id']}, Backend: {device['backend']})")
    
    # 让用户选择设备
    try:
        choice = input(f"请选择要使用的摄像头设备 (0-{len(devices)-1}, 默认0): ")
        if choice.strip():
            camera_id = int(choice)
            if camera_id < 0 or camera_id >= len(devices):
                print(f"无效的选择，默认使用设备0")
                camera_id = 0
        else:
            camera_id = 0
    except ValueError:
        print(f"输入无效，默认使用设备0")
        camera_id = 0
    
    # 使用选定的设备运行测试
    print(f"正在使用设备 {camera_id}: {devices[camera_id]['name']}")
    tester = CameraIntegrationTester(camera_id=devices[camera_id]['id'])
    tester.run()
