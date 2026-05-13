"""
:brief 人员跟随模块
:desc
    基于视觉检测和 LiDAR 避障的人员跟随控制模块。
    通过状态机管理跟随流程（IDLE → SEARCHING → FOLLOWING → LOST），
    使用 PID 控制器平滑跟踪目标人员，并融合 LiDAR 数据进行障碍物规避。

:author AI
:date 2026/03/18
:version 1.0.1
:history
    1.0.1 - 2026/03/21
        :brief 统一日志为 Logger.get_logger
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import math
import threading
import time
import uuid
from typing import Optional, Dict, Any, List, Tuple, TYPE_CHECKING

from core.init.submod import SubModule
from sub.logger import Logger

# 公共事件
from core.pub.event.behavior import FollowStartEvent, FollowStopEvent, FollowStatusEvent
from core.pub.event.vision import DetectionResultEvent
from core.pub.event.navigation import LidarScanEvent
from core.pub.event.interaction import VoiceConfirmRequestEvent, VoiceConfirmResponseEvent

# 底盘事件
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent

# TTS 事件
from sub.text_to_speech.events import TTSRequestEvent

# 状态键
from .states import (
    KEY_PERSON_FOLLOWER_STATE,
    KEY_PERSON_FOLLOWER_TARGET_DISTANCE,
    KEY_PERSON_FOLLOWER_TARGET_ANGLE,
    KEY_PERSON_FOLLOWER_TARGET_FOUND,
    STATE_IDLE,
    STATE_SEARCHING,
    STATE_CONFIRMING,
    STATE_FOLLOWING,
    STATE_LOST,
    STATE_CONFIRMING_LOST,
)

logger = Logger.get_logger("PersonFollower")


class SimplePID:
    """
    :brief 简易 PID 控制器
    :desc 用于线速度和角速度的闭环控制
    """

    def __init__(self, kp: float, ki: float, kd: float, output_min: float, output_max: float):
        """
        :brief 初始化 PID 控制器
        :param kp: 比例系数
        :param ki: 积分系数
        :param kd: 微分系数
        :param output_min: 输出下限
        :param output_max: 输出上限
        """
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.output_min = output_min
        self.output_max = output_max
        self._integral: float = 0.0
        self._prev_error: float = 0.0
        self._last_time: Optional[float] = None

    def compute(self, error: float, dt: float) -> float:
        """
        :brief 计算 PID 输出
        :param error: 当前误差
        :param dt: 时间步长（秒）
        :return: 经过限幅的控制输出
        """
        if dt <= 0:
            return 0.0

        # 比例项
        p = self.kp * error

        # 积分项（带抗饱和）
        self._integral += error * dt
        integral_limit = (self.output_max - self.output_min) / 2.0
        self._integral = max(-integral_limit, min(integral_limit, self._integral))
        i = self.ki * self._integral

        # 微分项
        d = self.kd * (error - self._prev_error) / dt
        self._prev_error = error

        # 限幅输出
        output = p + i + d
        return max(self.output_min, min(self.output_max, output))

    def reset(self) -> None:
        """
        :brief 重置 PID 内部状态
        """
        self._integral = 0.0
        self._prev_error = 0.0
        self._last_time = None


class PersonFollower(SubModule):
    """
    :brief 人员跟随控制器
    :desc
        接收视觉检测结果，锁定目标人员并通过底盘控制器跟随。
        融合 LiDAR 数据进行前方障碍物规避。

    :attention
        - 需要 YOLO 检测模块（yolo_detector）提供 DetectionResultEvent
        - 需要 LiDAR 模块（lidar_controller）提供 LidarScanEvent
        - 需要底盘控制模块（controller）执行运动指令
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "PersonFollower"

        # 状态机
        self._state: str = STATE_IDLE
        self._lock: threading.Lock = threading.Lock()

        # 跟随参数（由配置加载）
        self._follow_distance: float = 1.0
        self._distance_tolerance: float = 0.3
        self._max_speed: float = 0.3
        self._min_speed: float = 0.05
        self._lost_timeout: float = 5.0
        self._search_timeout: float = 30.0
        self._search_rotation_speed: float = 0.3
        self._obstacle_distance: float = 0.4
        self._camera_fov: float = 60.0
        self._person_height_ref: float = 1.7

        # TTS 反馈文本
        self._tts_feedback: Dict[str, str] = {}

        # PID 控制器
        self._linear_pid: Optional[SimplePID] = None
        self._angular_pid: Optional[SimplePID] = None

        # 目标跟踪数据（锁保护）
        self._target_bbox: Optional[Tuple[float, float, float, float]] = None
        self._target_distance: float = 0.0
        self._target_angle: float = 0.0
        self._obstacle_min_distance: float = float("inf")

        # 计时器
        self._lost_timer: float = 0.0
        self._lost_watchdog: Optional[threading.Timer] = None
        self._search_timer: float = 0.0
        self._last_detection_time: float = 0.0
        self._last_control_time: float = 0.0

        # 语音确认相关
        self._confirm_id: Optional[str] = None
        self._confirm_timeout: float = 10.0

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化人员跟随模块
        :param kwargs: 配置覆盖参数
        """
        try:
            # 1. 加载配置
            config = self._load_config("person_follower", overrides=kwargs)
            self._apply_config(config)

            # 2. 初始化 PID 控制器
            self._init_pid_controllers(config)

            # 3. 初始化状态
            self._set_state(STATE_IDLE)
            self._reset_tracking_data()
            self._last_control_time = time.time()

            # 4. 订阅事件
            self.subscribe_events()

            self._initialized = True
            logger.info("[Follow] 人员跟随模块初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")
            raise

    def shutdown(self) -> None:
        """
        :brief 关闭人员跟随模块
        """
        try:
            # 停止跟随
            if self._state != STATE_IDLE:
                self._stop_following()

            # 取消订阅
            self.unsubscribe_events()

            self._initialized = False
            logger.info("[Follow] 人员跟随模块已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, **kwargs) -> None:
        """
        :brief 重启模块
        :param kwargs: 新配置参数
        """
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        """
        :brief 订阅所需事件
        """
        self.eventBus.subscribe(FollowStartEvent, self._on_follow_start)
        self.eventBus.subscribe(FollowStopEvent, self._on_follow_stop)
        self.eventBus.subscribe(DetectionResultEvent, self._on_detection_result)
        self.eventBus.subscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.subscribe(VoiceConfirmResponseEvent, self._on_confirm_response)

    def unsubscribe_events(self) -> None:
        """
        :brief 取消订阅事件
        """
        self.eventBus.unsubscribe(FollowStartEvent, self._on_follow_start)
        self.eventBus.unsubscribe(FollowStopEvent, self._on_follow_stop)
        self.eventBus.unsubscribe(DetectionResultEvent, self._on_detection_result)
        self.eventBus.unsubscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.unsubscribe(VoiceConfirmResponseEvent, self._on_confirm_response)

    # ============ 事件处理 ============

    def _on_follow_start(self, event: FollowStartEvent) -> None:
        """
        :brief 处理跟随启动事件
        :param event: FollowStartEvent
        """
        with self._lock:
            if self._state != STATE_IDLE:
                logger.info("[Follow] 已在跟随/搜索中，忽略重复启动")
                return

            self._follow_distance = event.follow_distance
            self._set_state(STATE_SEARCHING)
            self._search_timer = time.time()
            self._reset_tracking_data()

        logger.info(f"[Follow] 开始搜索目标，跟随距离: {event.follow_distance:.2f}m")
        self._publish_tts("searching")
        self._start_search_rotation()

    def _on_follow_stop(self, event: FollowStopEvent) -> None:
        """
        :brief 处理跟随停止事件
        :param event: FollowStopEvent
        """
        logger.info(f"[Follow] 收到停止指令，原因: {event.reason or '手动停止'}")
        self._stop_following()
        self._publish_tts("stopped")

    def _on_detection_result(self, event: DetectionResultEvent) -> None:
        """
        :brief 处理检测结果事件
        :param event: DetectionResultEvent，包含检测框列表
        """
        with self._lock:
            if self._state == STATE_IDLE:
                return
            current_state = self._state

        # 过滤出 person 类别
        persons = [d for d in event.detections if d.get("class_name") == "person" and d.get("confidence", 0) > 0.3]

        if not persons:
            self._handle_no_person(current_state)
            return

        # 选择最大 bbox（最近的人）
        best = max(persons, key=lambda d: self._bbox_area(d.get("bbox", [0, 0, 0, 0])))
        bbox = best.get("bbox", [0, 0, 0, 0])  # [x1, y1, x2, y2] 归一化

        # 计算目标角度和距离
        cx = (bbox[0] + bbox[2]) / 2.0
        bbox_height = bbox[3] - bbox[1]

        fov_rad = math.radians(self._camera_fov)
        target_angle = (cx - 0.5) * fov_rad

        # 粗略估算距离（基于人体高度参考值和 bbox 高度比例）
        if bbox_height > 0.01:
            target_distance = self._person_height_ref / (bbox_height * 2.0 * math.tan(fov_rad / 2.0))
        else:
            target_distance = float("inf")

        now = time.time()

        with self._lock:
            self._target_bbox = tuple(bbox)
            self._target_distance = target_distance
            self._target_angle = target_angle
            self._last_detection_time = now

            if self._state == STATE_SEARCHING:
                # 首次检测到人 → 进入确认状态
                self._set_state(STATE_CONFIRMING)
                logger.info(
                    f"[Detection] 检测到目标，距离: {target_distance:.2f}m, 角度: {math.degrees(target_angle):.1f}°，等待用户确认"
                )
                self._update_state_store(target_distance, target_angle, True)

                # 停止搜索旋转
                self.eventBus.publish(ChassisStopEvent(source=self.module_name))

                # 请求语音确认
                self._request_voice_confirm("confirm_prompt", "follow_confirm")
                return

            elif self._state == STATE_CONFIRMING:
                # 确认等待中，持续更新目标信息但不开始跟随
                self._update_state_store(target_distance, target_angle, True)
                return

            elif self._state == STATE_CONFIRMING_LOST:
                # 丢失确认等待中，目标重新出现 → 直接恢复跟随
                self._cancel_lost_watchdog()
                self._confirm_id = None
                self._set_state(STATE_FOLLOWING)
                logger.info(f"[Detection] 确认等待中目标重新出现，距离: {target_distance:.2f}m，恢复跟随")
                self._update_state_store(target_distance, target_angle, True)
                self._publish_tts("reacquired")
                # 继续执行跟随控制

            elif self._state == STATE_LOST:
                self._cancel_lost_watchdog()
                self._set_state(STATE_FOLLOWING)
                logger.info(f"[Detection] 目标重新捕获，距离: {target_distance:.2f}m")
                self._publish_tts("reacquired")

            elif self._state == STATE_FOLLOWING:
                pass  # 正常跟随，继续控制

            # 更新 StateStore
            self._update_state_store(target_distance, target_angle, True)

        # 执行跟随控制
        self._update_follow_control()

    def _on_lidar_scan(self, event: LidarScanEvent) -> None:
        """
        :brief 处理 LiDAR 扫描事件
        :param event: LidarScanEvent，包含扫描点列表
        """
        with self._lock:
            if self._state == STATE_IDLE:
                return

        # 提取前方扇区障碍物（-30° ~ +30°）
        min_dist = float("inf")
        for point in event.scan_points:
            if len(point) < 2:
                continue
            angle, distance = point[0], point[1]
            # 角度归一化到 -180 ~ 180
            while angle > 180:
                angle -= 360
            while angle < -180:
                angle += 360
            # 前方扇区
            if -30 <= angle <= 30 and distance > 0:
                min_dist = min(min_dist, distance)

        with self._lock:
            self._obstacle_min_distance = min_dist

    # ============ 控制逻辑 ============

    def _update_follow_control(self) -> None:
        """
        :brief 更新跟随控制输出
        :desc 使用 PID 控制器计算线速度和角速度，融合障碍物避让
        """
        now = time.time()

        with self._lock:
            if self._state != STATE_FOLLOWING:
                return
            target_distance = self._target_distance
            target_angle = self._target_angle
            obstacle_dist = self._obstacle_min_distance
            follow_distance = self._follow_distance
            state = self._state

        dt = now - self._last_control_time
        self._last_control_time = now
        if dt <= 0 or dt > 1.0:
            dt = 0.05  # 防止异常 dt

        # PID 计算
        distance_error = target_distance - follow_distance
        angular_error = -target_angle  # 负号：目标在右侧时需要右转（负角速度）

        linear_speed = self._linear_pid.compute(distance_error, dt)
        angular_speed = self._angular_pid.compute(angular_error, dt)

        # 距离容差内不移动
        if abs(distance_error) < self._distance_tolerance:
            linear_speed = 0.0

        # 障碍物规避：前方有障碍物时减速或停止
        if obstacle_dist < self._obstacle_distance:
            ratio = max(0.0, obstacle_dist / self._obstacle_distance)
            linear_speed = linear_speed * ratio
            logger.debug(f"[Obstacle] 前方障碍物 {obstacle_dist:.2f}m，线速度缩放 {ratio:.2f}")

        # 速度限幅
        if abs(linear_speed) > self._max_speed:
            linear_speed = math.copysign(self._max_speed, linear_speed)
        if 0 < abs(linear_speed) < self._min_speed:
            linear_speed = math.copysign(self._min_speed, linear_speed)

        # 发布底盘控制指令
        self.eventBus.publish(
            ChassisMoveEvent(
                source=self.module_name,
                linear_speed=linear_speed,
                angular_speed=angular_speed,
            )
        )

        # 发布跟随状态
        self.eventBus.publish(
            FollowStatusEvent(
                source=self.module_name,
                state=state,
                target_distance=target_distance,
                target_angle=target_angle,
                target_found=True,
            )
        )

    def _start_search_rotation(self) -> None:
        """
        :brief 启动搜索旋转（慢速原地旋转寻找目标）
        """
        self.eventBus.publish(
            ChassisMoveEvent(
                source=self.module_name,
                linear_speed=0.0,
                angular_speed=self._search_rotation_speed,
            )
        )

    def _stop_following(self) -> None:
        """
        :brief 停止跟随，复位状态
        """
        with self._lock:
            self._cancel_lost_watchdog()
            self._confirm_id = None
            self._set_state(STATE_IDLE)
            self._reset_tracking_data()

        # 停止底盘
        self.eventBus.publish(ChassisStopEvent(source=self.module_name))

        # 重置 PID
        if self._linear_pid:
            self._linear_pid.reset()
        if self._angular_pid:
            self._angular_pid.reset()

        # 更新 StateStore
        self._update_state_store(0.0, 0.0, False)

    # ============ 无目标处理 ============

    def _handle_no_person(self, current_state: str) -> None:
        """
        :brief 未检测到目标时的处理逻辑
        :param current_state: 当前状态
        """
        now = time.time()

        with self._lock:
            if current_state == STATE_FOLLOWING:
                # 跟随中丢失 → 转为 LOST
                self._set_state(STATE_LOST)
                self._lost_timer = now
                # 启动看门狗定时器，防止无检测事件时永远停留在 LOST
                self._cancel_lost_watchdog()
                self._lost_watchdog = threading.Timer(
                    self._lost_timeout,
                    self._on_lost_timeout,
                )
                self._lost_watchdog.daemon = True
                self._lost_watchdog.start()
                logger.info("[Detection] 目标丢失，进入搜索模式")
                self._publish_tts("lost")
                self._update_state_store(self._target_distance, self._target_angle, False)

            elif current_state == STATE_LOST:
                elapsed = now - self._lost_timer
                if elapsed > self._lost_timeout:
                    # 丢失超时 → 请求语音确认是否继续搜索
                    self._cancel_lost_watchdog()
                    self._set_state(STATE_CONFIRMING_LOST)
                    logger.info(f"[Detection] 丢失超时 ({self._lost_timeout:.1f}s)，询问用户是否继续")
                    self._update_state_store(0.0, 0.0, False)

                    self.eventBus.publish(ChassisStopEvent(source=self.module_name))
                    if self._linear_pid:
                        self._linear_pid.reset()
                    if self._angular_pid:
                        self._angular_pid.reset()

                    self._request_voice_confirm("lost_confirm_prompt", "lost_confirm")
                    return

            elif current_state == STATE_CONFIRMING:
                # 确认等待中目标消失，仍然等待用户确认
                self._update_state_store(0.0, 0.0, False)
                return

            elif current_state == STATE_CONFIRMING_LOST:
                # 已在确认中，不做额外处理
                return

            elif current_state == STATE_SEARCHING:
                elapsed = now - self._search_timer
                if elapsed > self._search_timeout:
                    # 搜索超时 → IDLE
                    self._set_state(STATE_IDLE)
                    logger.info(f"[Detection] 搜索超时 ({self._search_timeout:.1f}s)，放弃搜索")
                    self._publish_tts("timeout")
                    self._update_state_store(0.0, 0.0, False)

                    self.eventBus.publish(ChassisStopEvent(source=self.module_name))
                    return
                # 搜索中继续旋转
                self._start_search_rotation()

        # LOST 状态下继续慢速搜索旋转
        if current_state == STATE_LOST:
            self._start_search_rotation()

    # ============ 辅助方法 ============

    def _apply_config(self, config: Dict[str, Any]) -> None:
        """
        :brief 应用配置参数
        :param config: 配置字典
        """
        self._follow_distance = config.get("follow_distance", 1.0)
        self._distance_tolerance = config.get("distance_tolerance", 0.3)
        self._max_speed = config.get("max_speed", 0.3)
        self._min_speed = config.get("min_speed", 0.05)
        self._lost_timeout = config.get("lost_timeout", 5.0)
        self._search_timeout = config.get("search_timeout", 30.0)
        self._search_rotation_speed = config.get("search_rotation_speed", 0.3)
        self._obstacle_distance = config.get("obstacle_distance", 0.4)
        self._camera_fov = config.get("camera_fov", 60.0)
        self._person_height_ref = config.get("person_height_ref", 1.7)
        self._tts_feedback = config.get("tts_feedback", {})
        self._confirm_timeout = config.get("confirm_timeout", 10.0)

    def _init_pid_controllers(self, config: Dict[str, Any]) -> None:
        """
        :brief 初始化 PID 控制器
        :param config: 配置字典
        """
        pid_cfg = config.get("pid", {})

        linear_cfg = pid_cfg.get("linear", {})
        self._linear_pid = SimplePID(
            kp=linear_cfg.get("kp", 0.5),
            ki=linear_cfg.get("ki", 0.0),
            kd=linear_cfg.get("kd", 0.1),
            output_min=-self._max_speed,
            output_max=self._max_speed,
        )

        angular_cfg = pid_cfg.get("angular", {})
        self._angular_pid = SimplePID(
            kp=angular_cfg.get("kp", 1.5),
            ki=angular_cfg.get("ki", 0.0),
            kd=angular_cfg.get("kd", 0.2),
            output_min=-2.0,
            output_max=2.0,
        )

    def _set_state(self, new_state: str) -> None:
        """
        :brief 设置跟随状态（需在锁内调用）
        :param new_state: 新状态
        """
        old_state = self._state
        self._state = new_state
        self.stateStore.set(KEY_PERSON_FOLLOWER_STATE, new_state)
        if old_state != new_state:
            logger.info(f"[Follow] 状态转换: {old_state} → {new_state}")

    def _cancel_lost_watchdog(self) -> None:
        """
        :brief 取消 LOST 状态看门狗定时器
        """
        if self._lost_watchdog is not None:
            self._lost_watchdog.cancel()
            self._lost_watchdog = None

    def _on_lost_timeout(self) -> None:
        """
        :brief LOST 状态超时回调，询问用户是否继续搜索
        :desc 由 Timer 线程调用，需获取锁并检查状态防止竞态
        """
        with self._lock:
            if self._state != STATE_LOST:
                return
            self._lost_watchdog = None
            self._set_state(STATE_CONFIRMING_LOST)
            self._update_state_store(0.0, 0.0, False)

        # 停止底盘
        self.eventBus.publish(ChassisStopEvent(source=self.module_name))
        if self._linear_pid:
            self._linear_pid.reset()
        if self._angular_pid:
            self._angular_pid.reset()

        logger.info("[PersonFollower] 目标丢失超时，询问用户是否继续搜索")
        self._request_voice_confirm("lost_confirm_prompt", "lost_confirm")

    def _reset_tracking_data(self) -> None:
        """
        :brief 重置跟踪数据（需在锁内调用）
        """
        self._target_bbox = None
        self._target_distance = 0.0
        self._target_angle = 0.0
        self._obstacle_min_distance = float("inf")
        self._lost_timer = 0.0
        self._search_timer = 0.0

    def _update_state_store(self, distance: float, angle: float, found: bool) -> None:
        """
        :brief 更新 StateStore 中的跟随状态
        :param distance: 目标距离
        :param angle: 目标角度
        :param found: 是否找到目标
        """
        self.stateStore.set(KEY_PERSON_FOLLOWER_TARGET_DISTANCE, distance)
        self.stateStore.set(KEY_PERSON_FOLLOWER_TARGET_ANGLE, angle)
        self.stateStore.set(KEY_PERSON_FOLLOWER_TARGET_FOUND, found)

    def _publish_tts(self, key: str) -> None:
        """
        :brief 发布 TTS 语音反馈
        :param key: tts_feedback 配置中的键名
        """
        text = self._tts_feedback.get(key, "")
        if text:
            try:
                self.eventBus.publish(
                    TTSRequestEvent(
                        source=self.module_name,
                        text=text,
                        priority=5,
                    )
                )
            except Exception as e:
                logger.debug(f"[Follow] TTS 发布失败: {e}")

    # ============ 语音确认 ============

    def _on_confirm_response(self, event: VoiceConfirmResponseEvent) -> None:
        """
        :brief 处理语音确认响应
        :param event: VoiceConfirmResponseEvent
        """
        with self._lock:
            # 只处理自己发出的确认请求
            if self._confirm_id is None or event.confirmation_id != self._confirm_id:
                return
            current_state = self._state
            self._confirm_id = None

        if current_state == STATE_CONFIRMING:
            self._handle_follow_confirm(event)
        elif current_state == STATE_CONFIRMING_LOST:
            self._handle_lost_confirm(event)

    def _handle_follow_confirm(self, event: VoiceConfirmResponseEvent) -> None:
        """
        :brief 处理跟随确认结果
        :desc 用户确认后开始跟随，拒绝或超时则回到 IDLE
        """
        if event.confirmed:
            with self._lock:
                self._set_state(STATE_FOLLOWING)
            logger.info("[Follow] 用户确认跟随")
            self._publish_tts("confirm_accepted")
            self._update_follow_control()
        else:
            reason = "用户拒绝" if not event.timed_out else "确认超时"
            with self._lock:
                self._set_state(STATE_IDLE)
                self._reset_tracking_data()
            self._update_state_store(0.0, 0.0, False)
            self.eventBus.publish(ChassisStopEvent(source=self.module_name))

            tts_key = "confirm_timeout" if event.timed_out else "confirm_rejected"
            logger.info(f"[Follow] {reason}，取消跟随")
            self._publish_tts(tts_key)
            self.eventBus.publish(FollowStopEvent(reason=reason))

    def _handle_lost_confirm(self, event: VoiceConfirmResponseEvent) -> None:
        """
        :brief 处理丢失确认结果
        :desc 用户确认继续搜索，否则停止跟随
        """
        if event.confirmed:
            with self._lock:
                self._set_state(STATE_SEARCHING)
                self._search_timer = time.time()
                self._reset_tracking_data()
            logger.info("[Follow] 用户确认继续搜索")
            self._publish_tts("lost_confirm_accepted")
            self._start_search_rotation()
        else:
            with self._lock:
                self._set_state(STATE_IDLE)
                self._reset_tracking_data()
            self._update_state_store(0.0, 0.0, False)
            logger.info("[Follow] 用户放弃搜索，停止跟随")
            self._publish_tts("stopped")
            self.eventBus.publish(FollowStopEvent(reason="user_cancelled"))

    def _request_voice_confirm(self, tts_key: str, confirm_prefix: str) -> None:
        """
        :brief 发起语音确认请求
        :param tts_key: tts_feedback 中的提示语键名
        :param confirm_prefix: 确认 ID 前缀
        """
        prompt = self._tts_feedback.get(tts_key, "")
        if not prompt:
            # 没有配置提示语，降级为直接确认（跟随）或直接停止（丢失）
            logger.warning(f"[Follow] 未配置 TTS 提示语 '{tts_key}'，跳过确认")
            if "lost" in confirm_prefix:
                with self._lock:
                    self._set_state(STATE_IDLE)
                    self._reset_tracking_data()
                self._update_state_store(0.0, 0.0, False)
                self.eventBus.publish(FollowStopEvent(reason="lost_timeout"))
            else:
                with self._lock:
                    self._set_state(STATE_FOLLOWING)
                self._publish_tts("found")
            return

        confirm_id = f"{confirm_prefix}_{uuid.uuid4().hex[:8]}"
        with self._lock:
            self._confirm_id = confirm_id

        self.eventBus.publish(
            VoiceConfirmRequestEvent(
                source=self.module_name,
                prompt=prompt,
                confirmation_id=confirm_id,
                timeout=self._confirm_timeout,
            )
        )

    @staticmethod
    def _bbox_area(bbox: List[float]) -> float:
        """
        :brief 计算归一化 bbox 面积
        :param bbox: [x1, y1, x2, y2] 归一化坐标
        :return: bbox 面积
        """
        if len(bbox) < 4:
            return 0.0
        return max(0.0, bbox[2] - bbox[0]) * max(0.0, bbox[3] - bbox[1])


__all__ = ["PersonFollower"]
