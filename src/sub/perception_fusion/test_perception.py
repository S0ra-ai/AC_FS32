'''
:brief 感知层测试模块
:desc 测试感知层组件的功能和性能
'''
import unittest
import sys
import os
import numpy as np
import time
from unittest.mock import MagicMock, patch

# 添加项目根目录到Python路径，确保能导入所有模块
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.append(project_root)

# 使用绝对导入替代相对导入
from src.sub.perception_fusion.perception_manager import PerceptionManager, get_perception_manager, shutdown_perception_manager
from src.sub.perception_fusion.lidar_perception import LidarPerception
from src.sub.perception_fusion.slam_based_mapping import SLAMBasedMapping
from src.sub.perception_fusion.dynamic_obstacle_layer import DynamicObstacleLayer
from src.sub.perception_fusion.visual_fusion import VisualFusion
from src.sub.perception_fusion.events import LidarScanEvent, ObstacleDetectedEvent, VisionFrameEvent


class TestLidarPerception(unittest.TestCase):
    """测试激光雷达感知组件"""
    
    def setUp(self):
        """设置测试环境"""
        self.event_bus = MagicMock()
        self.state_store = MagicMock()
        self.data_buffer = MagicMock()
        self.lidar_stream = MagicMock()
        
        self.lidar_perception = LidarPerception(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
            lidar_stream=self.lidar_stream
        )
    
    def test_initialization(self):
        """测试初始化"""
        self.assertFalse(self.lidar_perception.enabled)
        self.assertFalse(self.lidar_perception.running)
        self.assertEqual(len(self.lidar_perception.obstacles), 0)
    
    def test_enable_disable(self):
        """测试启用和禁用功能"""
        self.lidar_perception.enable()
        self.assertTrue(self.lidar_perception.enabled)
        self.assertTrue(self.lidar_perception.running)
        
        self.lidar_perception.disable()
        self.assertFalse(self.lidar_perception.enabled)
        self.assertFalse(self.lidar_perception.running)
        self.assertEqual(len(self.lidar_perception.obstacles), 0)
    
    @patch('numpy.random.normal')
    def test_process_lidar_scan(self, mock_normal):
        """测试处理激光雷达扫描数据"""
        # 模拟数据
        mock_normal.return_value = 0.0
        
        # 创建测试数据
        scan_data = {
            'timestamp': time.time(),
            'angles': np.linspace(0, 2*np.pi, 360),
            'distances': np.ones(360) * 5.0,
            'frame_id': 'test_frame_001'
        }
        
        # 启用组件
        self.lidar_perception.enable()
        
        # 处理扫描数据
        self.lidar_perception._on_lidar_data(scan_data)
        
        # 验证事件发布
        self.event_bus.publish.assert_called()
        self.assertGreater(len(self.lidar_perception.obstacles), 0)


class TestSLAMBasedMapping(unittest.TestCase):
    """测试SLAM环境建模组件"""
    
    def setUp(self):
        """设置测试环境"""
        self.event_bus = MagicMock()
        self.state_store = MagicMock()
        self.data_buffer = MagicMock()
        
        self.slam_mapping = SLAMBasedMapping(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer
        )
    
    def test_initialization(self):
        """测试初始化"""
        self.assertFalse(self.slam_mapping.enabled)
        self.assertFalse(self.slam_mapping.running)
        self.assertEqual(self.slam_mapping.occupancy_grid.shape, (500, 500))
    
    def test_enable_disable(self):
        """测试启用和禁用功能"""
        self.slam_mapping.enable()
        self.assertTrue(self.slam_mapping.enabled)
        self.assertTrue(self.slam_mapping.running)
        
        self.slam_mapping.disable()
        self.assertFalse(self.slam_mapping.enabled)
        self.assertFalse(self.slam_mapping.running)
    
    def test_map_update(self):
        """测试地图更新"""
        # 创建测试障碍物数据
        obstacles = [
            {
                'id': 'obs_001',
                'position': [5.0, 0.0, 0.0],
                'distance': 5.0,
                'angle': 0.0,
                'timestamp': time.time()
            }
        ]
        
        # 启用组件
        self.slam_mapping.enable()
        
        # 模拟事件
        event = ObstacleDetectedEvent(
            source="test",
            obstacles=obstacles,
            frame_id="test_frame_001",
            timestamp=time.time()
        )
        
        # 处理障碍物事件
        self.slam_mapping._on_obstacle_detected(event)
        
        # 验证地图更新
        self.event_bus.publish.assert_called()
        
        # 获取地图信息
        map_info = self.slam_mapping.get_map_info()
        self.assertIn('occupancy_grid', map_info)
        self.assertIn('resolution', map_info)


class TestDynamicObstacleLayer(unittest.TestCase):
    """测试动态避障层组件"""
    
    def setUp(self):
        """设置测试环境"""
        self.event_bus = MagicMock()
        self.state_store = MagicMock()
        self.data_buffer = MagicMock()
        
        self.obstacle_layer = DynamicObstacleLayer(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer
        )
    
    def test_initialization(self):
        """测试初始化"""
        self.assertFalse(self.obstacle_layer.enabled)
        self.assertFalse(self.obstacle_layer.running)
        self.assertEqual(len(self.obstacle_layer.obstacles), 0)
    
    def test_enable_disable(self):
        """测试启用和禁用功能"""
        self.obstacle_layer.enable()
        self.assertTrue(self.obstacle_layer.enabled)
        self.assertTrue(self.obstacle_layer.running)
        
        self.obstacle_layer.disable()
        self.assertFalse(self.obstacle_layer.enabled)
        self.assertFalse(self.obstacle_layer.running)
        self.assertEqual(len(self.obstacle_layer.obstacles), 0)
    
    def test_obstacle_tracking(self):
        """测试障碍物跟踪"""
        # 创建测试障碍物数据
        obstacles = [
            {
                'id': 'obs_001',
                'position': [5.0, 0.0, 0.0],
                'distance': 5.0,
                'angle': 0.0,
                'velocity': [0.5, 0.0, 0.0],
                'timestamp': time.time()
            }
        ]
        
        # 启用组件
        self.obstacle_layer.enable()
        
        # 模拟事件
        event = ObstacleDetectedEvent(
            source="test",
            obstacles=obstacles,
            frame_id="test_frame_001",
            timestamp=time.time()
        )
        
        # 处理障碍物事件
        self.obstacle_layer._on_obstacle_detected(event)
        
        # 验证事件发布
        self.event_bus.publish.assert_called()
        self.assertEqual(len(self.obstacle_layer.obstacles), 1)
        
        # 获取避障层信息
        layer_info = self.obstacle_layer.get_layer_info()
        self.assertIn('obstacles', layer_info)
        self.assertIn('count', layer_info)
        self.assertEqual(layer_info['count'], 1)


class TestVisualFusion(unittest.TestCase):
    """测试视觉信息融合组件"""
    
    def setUp(self):
        """设置测试环境"""
        self.event_bus = MagicMock()
        self.state_store = MagicMock()
        self.data_buffer = MagicMock()
        self.vision_stream = MagicMock()
        
        self.visual_fusion = VisualFusion(
            event_bus=self.event_bus,
            state_store=self.state_store,
            data_buffer=self.data_buffer,
            vision_stream=self.vision_stream
        )
    
    def test_initialization(self):
        """测试初始化"""
        self.assertFalse(self.visual_fusion.enabled)
        self.assertFalse(self.visual_fusion.running)
        self.assertEqual(len(self.visual_fusion.visual_obstacles), 0)
        self.assertEqual(len(self.visual_fusion.lidar_obstacles), 0)
        self.assertEqual(len(self.visual_fusion.fusion_results), 0)
    
    def test_enable_disable(self):
        """测试启用和禁用功能"""
        self.visual_fusion.enable()
        self.assertTrue(self.visual_fusion.enabled)
        self.assertTrue(self.visual_fusion.running)
        
        self.visual_fusion.disable()
        self.assertFalse(self.visual_fusion.enabled)
        self.assertFalse(self.visual_fusion.running)
        self.assertEqual(len(self.visual_fusion.visual_obstacles), 0)
        self.assertEqual(len(self.visual_fusion.lidar_obstacles), 0)
        self.assertEqual(len(self.visual_fusion.fusion_results), 0)
    
    @patch('cv2.cvtColor')
    @patch('cv2.GaussianBlur')
    @patch('cv2.Canny')
    @patch('cv2.findContours')
    def test_vision_processing(self, mock_find_contours, mock_canny, mock_blur, mock_cvt):
        """测试视觉处理功能"""
        # 模拟OpenCV函数返回值
        mock_cvt.return_value = np.zeros((480, 640), dtype=np.uint8)
        mock_blur.return_value = np.zeros((480, 640), dtype=np.uint8)
        mock_canny.return_value = np.zeros((480, 640), dtype=np.uint8)
        
        # 模拟轮廓
        contour = np.array([[[100, 100]], [[100, 200]], [[200, 200]], [[200, 100]]], dtype=np.int32)
        mock_find_contours.return_value = ([contour], None)
        
        # 创建测试图像数据
        image = np.zeros((480, 640, 3), dtype=np.uint8)
        frame_data = {
            'image': image,
            'timestamp': time.time(),
            'frame_id': 'test_frame_001'
        }
        
        # 启用组件
        self.visual_fusion.enable()
        
        # 处理视觉帧
        self.visual_fusion._on_vision_frame(frame_data)
        
        # 验证视觉障碍物检测
        self.assertEqual(len(self.visual_fusion.visual_obstacles), 1)
    
    def test_lidar_obstacle_processing(self):
        """测试激光雷达障碍物处理"""
        # 创建测试障碍物数据
        obstacles = [
            {
                'id': 'obs_001',
                'position': [5.0, 0.0, 0.0],
                'distance': 5.0,
                'angle': 0.0,
                'confidence': 0.9,
                'timestamp': time.time()
            }
        ]
        
        # 启用组件
        self.visual_fusion.enable()
        
        # 模拟事件
        event = ObstacleDetectedEvent(
            source="test",
            obstacles=obstacles,
            frame_id="test_frame_001",
            timestamp=time.time()
        )
        
        # 处理障碍物事件
        self.visual_fusion._on_lidar_obstacles(event)
        
        # 验证激光雷达障碍物存储
        self.assertEqual(len(self.visual_fusion.lidar_obstacles), 1)


class TestPerceptionManager(unittest.TestCase):
    """测试感知层管理器"""
    
    def setUp(self):
        """设置测试环境"""
        self.config = {
            "lidar": {
                "scan_rate": 10.0,
                "min_distance": 0.2,
                "max_distance": 50.0
            }
        }
        
        self.perception_manager = PerceptionManager(config=self.config)
    
    def test_initialization(self):
        """测试初始化"""
        self.assertFalse(self.perception_manager.enabled)
        self.assertFalse(self.perception_manager.running)
        self.assertIsNotNone(self.perception_manager.lidar_perception)
        self.assertIsNotNone(self.perception_manager.slam_mapping)
        self.assertIsNotNone(self.perception_manager.dynamic_obstacle_layer)
        self.assertIsNotNone(self.perception_manager.visual_fusion)
    
    def test_enable_disable(self):
        """测试启用和禁用功能"""
        self.perception_manager.enable()
        self.assertTrue(self.perception_manager.enabled)
        self.assertTrue(self.perception_manager.running)
        
        # 获取状态
        state = self.perception_manager.get_state()
        self.assertTrue(state["enabled"])
        self.assertTrue(state["running"])
        self.assertTrue(state["lidar"]["enabled"])
        self.assertTrue(state["map"]["enabled"])
        self.assertTrue(state["obstacle_layer"]["enabled"])
        self.assertTrue(state["vision"]["enabled"])
        self.assertTrue(state["fusion"]["enabled"])
        
        self.perception_manager.disable()
        self.assertFalse(self.perception_manager.enabled)
        self.assertFalse(self.perception_manager.running)
        
        # 获取状态
        state = self.perception_manager.get_state()
        self.assertFalse(state["enabled"])
        self.assertFalse(state["running"])
    
    def test_singleton_pattern(self):
        """测试单例模式"""
        # 获取第一个实例
        manager1 = get_perception_manager()
        
        # 获取第二个实例
        manager2 = get_perception_manager()
        
        # 验证是同一个实例
        self.assertIs(manager1, manager2)
        
        # 关闭实例
        shutdown_perception_manager()
        
        # 获取新实例
        manager3 = get_perception_manager()
        
        # 验证是新实例
        self.assertIsNot(manager1, manager3)
    
    def test_component_access(self):
        """测试组件访问"""
        # 启用管理器
        self.perception_manager.enable()
        
        # 获取障碍物列表
        obstacles = self.perception_manager.get_obstacles()
        self.assertIsInstance(obstacles, list)
        
        # 获取地图信息
        map_info = self.perception_manager.get_map()
        self.assertIsInstance(map_info, dict)
        
        # 获取避障层信息
        layer_info = self.perception_manager.get_obstacle_layer()
        self.assertIsInstance(layer_info, dict)
    
    def test_config_update(self):
        """测试配置更新"""
        new_config = {
            "lidar": {
                "scan_rate": 20.0
            },
            "fusion": {
                "fusion_rate": 20.0
            }
        }
        
        self.perception_manager.update_config(new_config)
        self.assertEqual(self.perception_manager.config["lidar"]["scan_rate"], 20.0)
        self.assertEqual(self.perception_manager.config["fusion"]["fusion_rate"], 20.0)


if __name__ == '__main__':
    unittest.main()
