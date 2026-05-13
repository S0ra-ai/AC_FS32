"""
:brief SLAM 子模块
:desc
    基于 2D 占据栅格的简化 SLAM 实现。
    订阅里程计和 LiDAR 数据，维护栅格地图并发布地图更新事件。
    支持地图保存/加载和后台自动保存。

:author Hiwonder
:date 2025/01/15
:version 1.2.1
:history
    1.2.1 - 2026/03/23
        :brief save_map() 防御性检查: 路径存在但非目录时先移除再创建
    1.2.0 - 2026/03/22
        :brief 地图保存路径改用 PROJECT_ROOT/data/maps 绝对路径
    1.1.0 - 2026/03/19
        :brief 新增 local/remote/hybrid 三种模式
    1.0.0 - 2025/01/15
        :brief 初始创建
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any, Dict, Optional

from core.init.submod import SubModule
from config import PROJECT_ROOT
from sub.logger import Logger

# 公共事件
from core.pub.event.navigation import (
    LidarScanEvent,
    MapUpdateEvent,
)
from sub.controller.events import OdometryUpdateEvent
from sub.ws_streamer.events import MapReceivedEvent

# 公共状态键
from core.pub.states.navigation import (
    KEY_NAV_SLAM_ACTIVE,
    KEY_NAV_SLAM_MAP_READY,
)

# 模块私有事件
from .events import (
    SlamStartEvent,
    SlamStopEvent,
    SlamSaveMapEvent,
    SlamLoadMapEvent,
    SlamResetMapEvent,
)

# 模块私有状态键
from .states import (
    KEY_SLAM_MODE,
    KEY_SLAM_POSITION_X,
    KEY_SLAM_POSITION_Y,
    KEY_SLAM_POSITION_YAW,
    KEY_SLAM_RUNNING,
    KEY_SLAM_MAP_ID,
    KEY_SLAM_MAP_RESOLUTION,
    KEY_SLAM_MAP_DATA_ID,
    KEY_SLAM_UPDATE_COUNT,
    KEY_SLAM_POSE_X,
    KEY_SLAM_POSE_Y,
    KEY_SLAM_POSE_YAW,
)

# 内部组件
from .occupancy_grid import OccupancyGrid
from .map_io import save_map as _save_map_file, load_map as _load_map_file

# 发布地图更新的最小栅格更新量
_MAP_PUBLISH_THRESHOLD = 100


class SlamModule(SubModule):
    """
    :brief 2D 占据栅格 SLAM 模块
    :desc
        接收里程计和 LiDAR 数据，通过 Bresenham 光线投射更新占据栅格。
        在栅格发生显著变化时通过 EventBus 发布 MapUpdateEvent，
        并将栅格数据存入 DataBuffer 供导航模块使用。
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "slam"
        self.logger = Logger.get_logger("SlamModule")

        # 运行模式: local / remote / hybrid
        self._mode: str = "local"

        # 占据栅格
        self._grid: Optional[OccupancyGrid] = None
        self._map_id: str = ""

        # 机器人位姿
        self._pose_x: float = 0.0
        self._pose_y: float = 0.0
        self._pose_yaw: float = 0.0
        self._pose_lock = threading.Lock()

        # 运行控制
        self._running = False

        # 自动保存线程
        self._auto_save_thread: Optional[threading.Thread] = None
        self._auto_save_interval: float = 30.0
        self._save_path: str = str(PROJECT_ROOT / "data" / "maps")

        # 地图更新追踪
        self._update_count: int = 0
        self._last_published_count: int = 0

        # DataBuffer 中当前地图数据的 ID
        self._map_data_id: Optional[str] = None

    # ============ 生命周期 ============

    def initialize(self, **kwargs: Any) -> None:
        """
        :brief 初始化 SLAM 模块
        :param kwargs: 覆盖配置参数
        """
        config = self._load_config("slam", overrides=kwargs)

        # 运行模式
        self._mode = config.get("mode", "local")
        self.logger.info(f"[Init] SLAM 模式: {self._mode}")

        # 地图参数
        map_cfg = config.get("map", {})
        resolution = map_cfg.get("resolution", 0.05)
        width = map_cfg.get("width", 200)
        height = map_cfg.get("height", 200)
        origin_x = map_cfg.get("origin_x", -5.0)
        origin_y = map_cfg.get("origin_y", -5.0)

        # remote 模式配置
        remote_cfg = config.get("remote", {})
        self._send_raw_scans = remote_cfg.get("send_raw_scans", True)
        self._receive_processed_map = remote_cfg.get("receive_processed_map", True)

        # hybrid 模式使用降分辨率本地栅格
        if self._mode == "hybrid":
            resolution = remote_cfg.get("local_preview_resolution", 0.2)
            self.logger.info(f"[Init] Hybrid 模式本地预览分辨率: {resolution}")

        # remote 模式不创建本地栅格
        if self._mode != "remote":
            self._grid = OccupancyGrid(width, height, resolution, origin_x, origin_y)
            sensor_cfg = config.get("sensor", {})
            self._grid.set_sensor_params(
                hit_prob=sensor_cfg.get("hit_probability", 0.9),
                miss_prob=sensor_cfg.get("miss_probability", 0.3),
                max_range=sensor_cfg.get("max_range", 8.0),
                min_range=sensor_cfg.get("min_range", 0.1),
            )
        else:
            self._grid = None

        # 保存配置 — 相对路径基于 PROJECT_ROOT
        raw_path = config.get("save_path", "data/maps")
        if os.path.isabs(raw_path):
            self._save_path = raw_path
        else:
            self._save_path = str(PROJECT_ROOT / raw_path)
        self._auto_save_interval = float(config.get("auto_save_interval", 30))

        # 生成地图 ID
        self._map_id = f"map_{int(time.monotonic() * 1000)}"
        self._update_count = 0
        self._last_published_count = 0

        # 订阅事件
        self.eventBus.subscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.subscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.subscribe(SlamStartEvent, self._on_start)
        self.eventBus.subscribe(SlamStopEvent, self._on_stop)
        self.eventBus.subscribe(SlamSaveMapEvent, self._on_save_map)
        self.eventBus.subscribe(SlamLoadMapEvent, self._on_load_map)
        self.eventBus.subscribe(SlamResetMapEvent, self._on_reset_map)

        # remote/hybrid 模式：订阅后端处理完的地图
        if self._mode in ("remote", "hybrid"):
            self.eventBus.subscribe(MapReceivedEvent, self._on_remote_map)

        # 初始化状态
        self.stateStore.set(KEY_NAV_SLAM_ACTIVE, True)
        self.stateStore.set(KEY_NAV_SLAM_MAP_READY, False)
        self.stateStore.set(KEY_SLAM_RUNNING, True)
        self.stateStore.set(KEY_SLAM_MODE, self._mode)
        self.stateStore.set(KEY_SLAM_POSITION_X, 0.0)
        self.stateStore.set(KEY_SLAM_POSITION_Y, 0.0)
        self.stateStore.set(KEY_SLAM_POSITION_YAW, 0.0)
        self.stateStore.set(KEY_SLAM_POSE_X, 0.0)
        self.stateStore.set(KEY_SLAM_POSE_Y, 0.0)
        self.stateStore.set(KEY_SLAM_POSE_YAW, 0.0)
        self.stateStore.set(KEY_SLAM_MAP_ID, self._map_id)
        self.stateStore.set(KEY_SLAM_MAP_RESOLUTION, resolution)
        self.stateStore.set(KEY_SLAM_UPDATE_COUNT, 0)

        # 启动建图
        self._running = True

        # 启动自动保存线程（remote 模式不需要）
        if self._auto_save_interval > 0 and self._mode != "remote":
            self._auto_save_thread = threading.Thread(
                target=self._auto_save_loop,
                daemon=True,
                name="slam-auto-save",
            )
            self._auto_save_thread.start()

        self._initialized = True
        self.logger.info("[Init] SLAM 初始化完成")

    def shutdown(self) -> None:
        """
        :brief 关闭 SLAM 模块
        """
        self._running = False

        # 等待自动保存线程退出
        if self._auto_save_thread is not None and self._auto_save_thread.is_alive():
            self._auto_save_thread.join(timeout=5.0)
            if self._auto_save_thread.is_alive():
                self.logger.warning("[Shutdown] 自动保存线程未能在超时内退出")
        self._auto_save_thread = None

        # 取消订阅事件
        self.eventBus.unsubscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.unsubscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.unsubscribe(SlamStartEvent, self._on_start)
        self.eventBus.unsubscribe(SlamStopEvent, self._on_stop)
        self.eventBus.unsubscribe(SlamSaveMapEvent, self._on_save_map)
        self.eventBus.unsubscribe(SlamLoadMapEvent, self._on_load_map)
        self.eventBus.unsubscribe(SlamResetMapEvent, self._on_reset_map)
        if self._mode in ("remote", "hybrid"):
            self.eventBus.unsubscribe(MapReceivedEvent, self._on_remote_map)

        # 释放 DataBuffer
        if self._map_data_id is not None:
            try:
                self.dataBuffer.release(self._map_data_id)
            except Exception as e:
                self.logger.debug(f"[Cleanup] 释放地图数据异常: {e}")
            self._map_data_id = None

        # 更新状态
        self.stateStore.set(KEY_NAV_SLAM_ACTIVE, False)
        self.stateStore.set(KEY_SLAM_RUNNING, False)

        self._initialized = False
        self.logger.info("[Shutdown] SLAM 已关闭")

    def restart(self, **kwargs: Any) -> None:
        """
        :brief 重启 SLAM 模块
        """
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件处理 ============

    def _on_odometry(self, event: OdometryUpdateEvent) -> None:
        """
        :brief 处理里程计更新，同步机器人位姿
        """
        with self._pose_lock:
            self._pose_x = event.x
            self._pose_y = event.y
            self._pose_yaw = event.yaw

        self.stateStore.set(KEY_SLAM_POSITION_X, event.x)
        self.stateStore.set(KEY_SLAM_POSITION_Y, event.y)
        self.stateStore.set(KEY_SLAM_POSITION_YAW, event.yaw)
        self.stateStore.set(KEY_SLAM_POSE_X, event.x)
        self.stateStore.set(KEY_SLAM_POSE_Y, event.y)
        self.stateStore.set(KEY_SLAM_POSE_YAW, event.yaw)

    def _on_lidar_scan(self, event: LidarScanEvent) -> None:
        """
        :brief 处理 LiDAR 扫描数据
        :desc
            local 模式: 更新本地占据栅格
            remote 模式: 仅转发原始数据到后端（via ws_streamer）
            hybrid 模式: 降分辨率本地更新 + 转发原始数据
        """
        if not self._running:
            return

        if not event.scan_points:
            return

        with self._pose_lock:
            px, py, pyaw = self._pose_x, self._pose_y, self._pose_yaw

        # remote / hybrid: 转发原始扫描数据（ws_streamer 订阅 LidarScanEvent）
        # LidarScanEvent 已经由 HAL 发布，ws_streamer 直接订阅即可
        # 这里无需额外操作，ws_streamer 自行消费

        # local / hybrid: 更新本地栅格
        if self._mode != "remote" and self._grid is not None:
            updated = self._grid.update_from_scan(px, py, pyaw, event.scan_points)
            self._update_count += updated
            self.stateStore.set(KEY_SLAM_UPDATE_COUNT, self._update_count)

            # 显著变化时发布地图更新
            if self._update_count - self._last_published_count >= _MAP_PUBLISH_THRESHOLD:
                self._publish_map_update()
                self._last_published_count = self._update_count

    def _on_start(self, event: SlamStartEvent) -> None:
        """
        :brief 启动 SLAM 建图
        """
        self._running = True
        self.stateStore.set(KEY_SLAM_RUNNING, True)
        self.stateStore.set(KEY_NAV_SLAM_ACTIVE, True)
        self.logger.info("[Control] SLAM 已启动")

    def _on_stop(self, event: SlamStopEvent) -> None:
        """
        :brief 停止 SLAM 建图（保留地图数据）
        """
        self._running = False
        self.stateStore.set(KEY_SLAM_RUNNING, False)
        self.stateStore.set(KEY_NAV_SLAM_ACTIVE, False)
        self.logger.info("[Control] SLAM 已停止")

    def _on_save_map(self, event: SlamSaveMapEvent) -> None:
        """
        :brief 处理保存地图事件
        """
        filename = event.filename if event.filename else None
        try:
            self.save_map(filename)
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _on_load_map(self, event: SlamLoadMapEvent) -> None:
        """
        :brief 处理加载地图事件
        """
        try:
            self.load_map(event.filename)
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _on_reset_map(self, event: SlamResetMapEvent) -> None:
        """
        :brief 处理重置地图事件
        """
        self.reset_map()

    def _on_remote_map(self, event: MapReceivedEvent) -> None:
        """
        :brief 接收后端处理完的地图数据
        :desc
            remote/hybrid 模式下，后端通过 ws_streamer 回传处理后的地图。
            将地图数据存入 DataBuffer 并发布 MapUpdateEvent。
        """
        if not event.map_data_id:
            return

        self.logger.info(
            f"[Remote] 收到后端地图 {event.map_data_id} ({event.width}x{event.height}, res={event.resolution})"
        )

        # 更新状态
        self.stateStore.set(KEY_SLAM_MAP_ID, event.map_data_id)
        self.stateStore.set(KEY_SLAM_MAP_RESOLUTION, event.resolution)
        self.stateStore.set(KEY_NAV_SLAM_MAP_READY, True)
        self.stateStore.set(KEY_SLAM_MAP_DATA_ID, event.map_data_id)

        # 发布地图更新事件供导航等模块使用
        self.eventBus.publish(
            MapUpdateEvent(
                source="slam",
                map_id=event.map_data_id,
                resolution=event.resolution,
                width=event.width,
                height=event.height,
            )
        )

    # ============ 地图操作 ============

    def save_map(self, filename: Optional[str] = None) -> None:
        """
        :brief 保存当前地图到文件
        :param filename: 文件名（不含路径和后缀），为 None 则使用 map_id
        """
        if self._grid is None:
            self.logger.warning("[Map] 无栅格数据可保存")
            return

        if filename is None:
            filename = self._map_id

        # 防御性检查：如果路径存在但不是目录（如被 git 跟踪的占位文件），先移除
        if os.path.exists(self._save_path) and not os.path.isdir(self._save_path):
            os.remove(self._save_path)
        os.makedirs(self._save_path, exist_ok=True)
        filepath = os.path.join(self._save_path, filename)

        metadata = {
            "map_id": self._map_id,
            "timestamp": time.time(),
            "update_count": self._update_count,
        }
        _save_map_file(self._grid, metadata, filepath)
        self.logger.info(f"[Map] 地图已保存: {filepath}")

    def load_map(self, filename: str) -> None:
        """
        :brief 从文件加载地图
        :param filename: 文件名（不含路径和后缀）
        """
        filepath = os.path.join(self._save_path, filename)
        grid_data, metadata = _load_map_file(filepath)

        w = metadata.get("width", grid_data.shape[1])
        h = metadata.get("height", grid_data.shape[0])
        res = metadata.get("resolution", 0.05)
        origin = metadata.get("origin", [-5.0, -5.0])

        self._grid = OccupancyGrid(w, h, res, origin[0], origin[1])
        self._grid.set_grid(grid_data)
        self._map_id = metadata.get("map_id", f"loaded_{int(time.monotonic() * 1000)}")
        self._update_count = metadata.get("update_count", 0)
        self._last_published_count = 0

        self.stateStore.set(KEY_SLAM_MAP_ID, self._map_id)
        self.stateStore.set(KEY_SLAM_MAP_RESOLUTION, res)
        self._publish_map_update()
        self.logger.info(f"[Map] 地图已加载: {filepath}")

    def reset_map(self) -> None:
        """
        :brief 重置地图为全未知状态
        """
        if self._grid is not None:
            self._grid.reset()
        self._update_count = 0
        self._last_published_count = 0
        self._map_id = f"map_{int(time.monotonic() * 1000)}"

        self.stateStore.set(KEY_SLAM_MAP_ID, self._map_id)
        self.stateStore.set(KEY_NAV_SLAM_MAP_READY, False)
        self.stateStore.set(KEY_SLAM_UPDATE_COUNT, 0)
        self.logger.info("[Map] 地图已重置")

    # ============ 内部方法 ============

    def _publish_map_update(self) -> None:
        """
        :brief 将栅格数据存入 DataBuffer 并发布 MapUpdateEvent
        """
        if self._grid is None:
            return

        # 释放旧数据
        if self._map_data_id is not None:
            try:
                self.dataBuffer.release(self._map_data_id)
            except Exception as e:
                self.logger.debug(f"[Cleanup] 释放地图数据异常: {e}")

        # 存入新数据
        self._map_data_id = self.dataBuffer.put(
            self._grid.get_grid(),
            metadata={
                "source": "slam",
                "map_id": self._map_id,
                "resolution": self._grid.resolution,
                "width": self._grid.width,
                "height": self._grid.height,
                "origin": list(self._grid.origin),
            },
        )

        self.stateStore.set(KEY_NAV_SLAM_MAP_READY, True)
        self.stateStore.set(KEY_SLAM_MAP_DATA_ID, self._map_data_id)

        self.eventBus.publish(
            MapUpdateEvent(
                source="slam",
                map_id=self._map_id,
                resolution=self._grid.resolution,
                width=self._grid.width,
                height=self._grid.height,
            )
        )

    def _auto_save_loop(self) -> None:
        """
        :brief 后台自动保存线程
        """
        while self._running:
            # 分段等待以支持快速退出
            waited = 0.0
            while waited < self._auto_save_interval and self._running:
                time.sleep(1.0)
                waited += 1.0

            if not self._running:
                break

            try:
                self.save_map()
            except Exception as e:
                self.handle_error(e, fatal=False, error_code="E6002")
