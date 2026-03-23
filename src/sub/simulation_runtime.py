'''
:brief 后端仿真运行时
:desc
    在仿真模式下接管机器人控制事件，维护统一的后端仿真状态，
    并发布标准里程计 / LiDAR / 底盘状态事件，供导航、SLAM、感知和前端共用。
'''
from __future__ import annotations

import copy
import math
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from core.init.submod import SubModule
from core.pub.event.navigation import LidarScanEvent, ObstacleDetectedEvent
from core.pub.event.simulation import (
    SimulationLidarEvent,
    SimulationModeEnterEvent,
    SimulationModeExitEvent,
    SimulationOdometryEvent,
)
from core.pub.states.system import (
    KEY_SYSTEM_EFFECTIVE_PLATFORM,
    KEY_SYSTEM_PHYSICAL_PLATFORM,
    KEY_SYSTEM_PLATFORM,
    KEY_SYSTEM_SIMULATION_MODE,
    KEY_SYSTEM_SIMULATION_PLATFORM,
    PLATFORM_KEY_TO_CONST,
)
from sub.controller.events import (
    ACTION_ARC_LEFT,
    ACTION_ARC_RIGHT,
    ACTION_BACKWARD,
    ACTION_FORWARD,
    ACTION_ROTATE_LEFT,
    ACTION_ROTATE_RIGHT,
    ACTION_SLOW_DOWN,
    ACTION_SPEED_UP,
    ACTION_STOP,
    ACTION_TURN_LEFT,
    ACTION_TURN_RIGHT,
    BuzzerEvent,
    ChassisEmergencyStopEvent,
    ChassisMoveEvent,
    ChassisPresetActionCompleteEvent,
    ChassisPresetActionEvent,
    ChassisStatusEvent,
    ChassisStopEvent,
    LEDEvent,
    MotionCompleteEvent,
    MotionErrorEvent,
    MotionEvent,
    OLEDEvent,
    OdometryUpdateEvent,
    PuppyActionEvent,
    PuppyArmEvent,
    PuppyGoHomeEvent,
    PuppyGaitEvent,
    PuppySelfBalanceEvent,
    PuppyStanceEvent,
    RGBEvent,
    SensorDataEvent,
    SensorRequestEvent,
)
from sub.controller.states import (
    KEY_CHASSIS_BATTERY_MV,
    KEY_CHASSIS_CURRENT_ANGULAR_SPEED,
    KEY_CHASSIS_CURRENT_LINEAR_SPEED,
    KEY_CHASSIS_IMU_DATA,
    KEY_CHASSIS_ODOM_ANGULAR_SPEED,
    KEY_CHASSIS_ODOM_LINEAR_SPEED,
    KEY_CHASSIS_ODOM_X,
    KEY_CHASSIS_ODOM_Y,
    KEY_CHASSIS_ODOM_YAW,
    KEY_CHASSIS_PRESET_ACTION,
    KEY_CHASSIS_STATE,
    KEY_CHASSIS_TARGET_ANGULAR_SPEED,
    KEY_CHASSIS_TARGET_LINEAR_SPEED,
    STATE_CHASSIS_EMERGENCY_STOP,
    STATE_CHASSIS_IDLE,
    STATE_CHASSIS_MOVING,
    STATE_CHASSIS_TURNING,
)
from sub.logger import Logger

logger = Logger.get_logger("SimulationRuntime")

KEY_SIM_ACTIVE = "simulation.active"
KEY_SIM_PLATFORM = "simulation.platform"
KEY_SIM_POSE_X = "simulation.pose.x"
KEY_SIM_POSE_Y = "simulation.pose.y"
KEY_SIM_POSE_THETA = "simulation.pose.theta"
KEY_SIM_LINEAR_SPEED = "simulation.linear_speed"
KEY_SIM_ANGULAR_SPEED = "simulation.angular_speed"
KEY_SIM_STEERING_ANGLE = "simulation.steering_angle"
KEY_SIM_COLLIDED = "simulation.collided"
KEY_SIM_LAST_COMMAND = "simulation.last_command"
KEY_SIM_OBSTACLES = "simulation.scene.obstacles"
KEY_SIM_DOG_STATE = "simulation.dog.state"
KEY_SIM_PERIPHERALS = "simulation.peripherals"


class SimulationRuntime(SubModule):
    '''
    :brief 仿真运行时
    :desc 统一消费机器人控制事件，在仿真模式下维护后端权威状态。
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "simulation_runtime"
        self.logger = logger

        self._lock = threading.RLock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        self._update_rate = 20.0
        self._lidar_rate = 5.0
        self._lidar_range_max = 5.0
        self._lidar_angle_increment_deg = 1.0
        self._battery_mv = 7400

        self._platform_key = "car"
        self._platform_specs: Dict[str, Dict[str, Any]] = {}
        self._obstacles: List[Dict[str, float]] = []

        self._state = {
            "x": 0.0,
            "y": 0.0,
            "theta": 0.0,
            "linear_speed": 0.0,
            "angular_speed": 0.0,
            "steering_angle": 0.0,
            "collided": False,
        }
        self._dog_state: Dict[str, Any] = {}
        self._peripherals: Dict[str, Any] = {}
        self._timed_action: Optional[Dict[str, Any]] = None
        self._last_collision_ts = 0.0
        self._last_lidar_ts = 0.0

    def initialize(self, **kwargs) -> None:
        defaults = {
            "update_rate": 20.0,
            "lidar_rate": 5.0,
            "lidar_range_max": 5.0,
            "lidar_angle_increment_deg": 1.0,
            "battery_mv": 7400,
            "default_obstacles": [],
        }
        config = self._load_config("simulation_runtime", overrides=kwargs, defaults=defaults)

        self._update_rate = max(5.0, float(config.get("update_rate", 20.0)))
        self._lidar_rate = max(1.0, float(config.get("lidar_rate", 5.0)))
        self._lidar_range_max = max(0.5, float(config.get("lidar_range_max", 5.0)))
        self._lidar_angle_increment_deg = max(1.0, float(config.get("lidar_angle_increment_deg", 1.0)))
        self._battery_mv = int(config.get("battery_mv", 7400))

        self._platform_specs = self._load_platform_specs()
        stored_platform = str(self.stateStore.get(KEY_SYSTEM_SIMULATION_PLATFORM, "car")).strip().lower()
        if stored_platform in self._platform_specs:
            self._platform_key = stored_platform
        self._obstacles = copy.deepcopy(config.get("default_obstacles", []))
        self._dog_state = self._default_dog_state()
        self._peripherals = self._default_peripherals()

        self._publish_state(reset_pose=True)
        self._sync_platform_states()

        self.subscribe_events()
        self._start_worker()
        self._initialized = True
        self.logger.info("仿真运行时初始化完成")

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self._stop_worker()
        self.unsubscribe_events()
        self._initialized = False
        self.logger.info("仿真运行时已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(SimulationModeEnterEvent, self._on_sim_enter)
        self.eventBus.subscribe(SimulationModeExitEvent, self._on_sim_exit)
        self.eventBus.subscribe(SimulationOdometryEvent, self._on_sim_odometry)
        self.eventBus.subscribe(SimulationLidarEvent, self._on_sim_lidar)
        self.eventBus.subscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.subscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.subscribe(ChassisEmergencyStopEvent, self._on_emergency_stop)
        self.eventBus.subscribe(ChassisPresetActionEvent, self._on_preset_action)
        self.eventBus.subscribe(MotionEvent, self._on_motion)
        self.eventBus.subscribe(PuppyStanceEvent, self._on_puppy_stance)
        self.eventBus.subscribe(PuppyGaitEvent, self._on_puppy_gait)
        self.eventBus.subscribe(PuppyActionEvent, self._on_puppy_action)
        self.eventBus.subscribe(PuppyArmEvent, self._on_puppy_arm)
        self.eventBus.subscribe(PuppyGoHomeEvent, self._on_puppy_go_home)
        self.eventBus.subscribe(PuppySelfBalanceEvent, self._on_puppy_self_balance)
        self.eventBus.subscribe(BuzzerEvent, self._on_buzzer)
        self.eventBus.subscribe(LEDEvent, self._on_led)
        self.eventBus.subscribe(RGBEvent, self._on_rgb)
        self.eventBus.subscribe(OLEDEvent, self._on_oled)
        self.eventBus.subscribe(SensorRequestEvent, self._on_sensor_request)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(SimulationModeEnterEvent, self._on_sim_enter)
        self.eventBus.unsubscribe(SimulationModeExitEvent, self._on_sim_exit)
        self.eventBus.unsubscribe(SimulationOdometryEvent, self._on_sim_odometry)
        self.eventBus.unsubscribe(SimulationLidarEvent, self._on_sim_lidar)
        self.eventBus.unsubscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.unsubscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.unsubscribe(ChassisEmergencyStopEvent, self._on_emergency_stop)
        self.eventBus.unsubscribe(ChassisPresetActionEvent, self._on_preset_action)
        self.eventBus.unsubscribe(MotionEvent, self._on_motion)
        self.eventBus.unsubscribe(PuppyStanceEvent, self._on_puppy_stance)
        self.eventBus.unsubscribe(PuppyGaitEvent, self._on_puppy_gait)
        self.eventBus.unsubscribe(PuppyActionEvent, self._on_puppy_action)
        self.eventBus.unsubscribe(PuppyArmEvent, self._on_puppy_arm)
        self.eventBus.unsubscribe(PuppyGoHomeEvent, self._on_puppy_go_home)
        self.eventBus.unsubscribe(PuppySelfBalanceEvent, self._on_puppy_self_balance)
        self.eventBus.unsubscribe(BuzzerEvent, self._on_buzzer)
        self.eventBus.unsubscribe(LEDEvent, self._on_led)
        self.eventBus.unsubscribe(RGBEvent, self._on_rgb)
        self.eventBus.unsubscribe(OLEDEvent, self._on_oled)
        self.eventBus.unsubscribe(SensorRequestEvent, self._on_sensor_request)

    def get_state_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "active": bool(self.stateStore.get(KEY_SYSTEM_SIMULATION_MODE, False)),
                "platform": self._platform_key,
                "physical_platform": self.get_physical_platform(),
                "effective_platform": self.get_effective_platform(),
                "pose": {
                    "x": self._state["x"],
                    "y": self._state["y"],
                    "theta": self._state["theta"],
                },
                "velocity": {
                    "linear": self._state["linear_speed"],
                    "angular": self._state["angular_speed"],
                    "steering_angle": self._state["steering_angle"],
                },
                "collided": self._state["collided"],
                "last_command": self.stateStore.get(KEY_SIM_LAST_COMMAND, "--"),
                "obstacles": copy.deepcopy(self._obstacles),
                "dog": copy.deepcopy(self._dog_state),
                "peripherals": copy.deepcopy(self._peripherals),
            }

    def set_obstacles(self, obstacles: List[Dict[str, Any]]) -> Dict[str, Any]:
        with self._lock:
            normalized: List[Dict[str, float]] = []
            for obs in obstacles:
                otype = str(obs.get("type", "rect"))
                x = float(obs.get("x", 0.0))
                y = float(obs.get("y", 0.0))
                if otype == "circle":
                    normalized.append({
                        "type": "circle",
                        "x": x,
                        "y": y,
                        "radius": max(0.02, float(obs.get("radius", 0.1))),
                    })
                else:
                    normalized.append({
                        "type": "rect",
                        "x": x,
                        "y": y,
                        "width": max(0.02, float(obs.get("width", 0.2))),
                        "height": max(0.02, float(obs.get("height", 0.2))),
                    })
            self._obstacles = normalized
        self._publish_state()
        return {"status": "ok", "count": len(self._obstacles)}

    def reset_scene(self, reset_obstacles: bool = False) -> Dict[str, Any]:
        with self._lock:
            self._reset_pose_locked()
            self._timed_action = None
            if reset_obstacles:
                self._obstacles = []
            self._dog_state = self._default_dog_state()
            self._peripherals = self._default_peripherals()
        self._publish_state(reset_pose=True)
        self._publish_odometry()
        self._publish_lidar()
        return {"status": "ok", "reset_obstacles": reset_obstacles}

    def inject_odometry(self, *, x: float, y: float, theta: float,
                        linear_speed: float, angular_speed: float) -> None:
        with self._lock:
            self._state["x"] = float(x)
            self._state["y"] = float(y)
            self._state["theta"] = float(theta)
            self._state["linear_speed"] = float(linear_speed)
            self._state["angular_speed"] = float(angular_speed)
            self._state["steering_angle"] = self._compute_steering_angle(
                self._state["linear_speed"],
                self._state["angular_speed"],
            )
        self._publish_state()
        self._publish_odometry()

    def inject_lidar(self, *, ranges: List[float], angle_min: float,
                     angle_increment: float) -> None:
        scan_points = []
        angle = angle_min
        for distance in ranges:
            scan_points.append((angle, float(distance), 100))
            angle += angle_increment
        self.eventBus.publish(LidarScanEvent(
            source=self.module_name,
            scan_points=scan_points,
            scan_time=time.time(),
        ))

    def _on_sim_enter(self, event: SimulationModeEnterEvent) -> None:
        platform_key = str(event.platform_type or "car").strip().lower()
        if platform_key not in PLATFORM_KEY_TO_CONST:
            platform_key = "car"
        with self._lock:
            self._platform_key = platform_key
            self._reset_pose_locked()
            self._timed_action = None
            self._dog_state = self._default_dog_state()
            self._peripherals = self._default_peripherals()
        self.stateStore.set(KEY_SYSTEM_SIMULATION_MODE, True)
        self.stateStore.set(KEY_SYSTEM_SIMULATION_PLATFORM, platform_key)
        self._sync_platform_states(active=True, platform_key=platform_key)
        self._set_last_command(f"simulation:{platform_key}")
        self._publish_state(reset_pose=True)
        self._publish_odometry()
        self._publish_lidar()

    def _on_sim_exit(self, event: SimulationModeExitEvent) -> None:
        with self._lock:
            self._reset_pose_locked()
            self._timed_action = None
            self._dog_state = self._default_dog_state()
            self._peripherals = self._default_peripherals()
        self.stateStore.set(KEY_SYSTEM_SIMULATION_MODE, False)
        self.stateStore.set(KEY_SYSTEM_SIMULATION_PLATFORM, "")
        self._sync_platform_states(active=False)
        self._set_last_command("simulation:exit")
        self._publish_state(reset_pose=True)

    def _on_move(self, event: ChassisMoveEvent) -> None:
        if not self._simulation_active():
            return
        with self._lock:
            self._state["linear_speed"] = float(event.linear_speed)
            self._state["angular_speed"] = float(event.angular_speed)
            self._state["steering_angle"] = self._compute_steering_angle(
                self._state["linear_speed"],
                self._state["angular_speed"],
            )
            self._timed_action = None
        self._set_last_command(
            f"move({event.linear_speed:.3f},{event.angular_speed:.3f})"
        )
        self._publish_state()
        self._publish_chassis_status()

    def _on_stop(self, event: ChassisStopEvent) -> None:
        if not self._simulation_active():
            return
        with self._lock:
            self._stop_motion_locked(emergency=bool(event.emergency))
            self._timed_action = None
        self._set_last_command("stop!" if event.emergency else "stop")
        self._publish_state()
        self._publish_chassis_status(emergency=bool(event.emergency))

    def _on_emergency_stop(self, event: ChassisEmergencyStopEvent) -> None:
        if not self._simulation_active():
            return
        with self._lock:
            self._stop_motion_locked(emergency=True)
            self._timed_action = None
        self._set_last_command(f"emergency:{event.reason or 'manual'}")
        self._publish_state()
        self._publish_chassis_status(emergency=True)

    def _on_preset_action(self, event: ChassisPresetActionEvent) -> None:
        if not self._simulation_active():
            return

        linear, angular = self._translate_preset_action(event)
        if event.action == ACTION_STOP:
            self._on_stop(ChassisStopEvent(source=self.module_name))
            return

        with self._lock:
            self._state["linear_speed"] = linear
            self._state["angular_speed"] = angular
            self._state["steering_angle"] = self._compute_steering_angle(linear, angular)
            self._timed_action = None
            if event.duration > 0:
                self._timed_action = {
                    "kind": "preset",
                    "action": event.action,
                    "deadline": time.time() + float(event.duration),
                }
        self.stateStore.set(KEY_CHASSIS_PRESET_ACTION, event.action)
        self._set_last_command(f"preset:{event.action}")
        self._publish_state()
        self._publish_chassis_status()

    def _on_motion(self, event: MotionEvent) -> None:
        if not self._simulation_active():
            return
        try:
            wheelbase = float(self._platform_specs[self._platform_key]["wheelbase"])
            steering_rad = math.radians(event.steering_angle)
            angular = 0.0
            if abs(event.speed) > 1e-6 and abs(steering_rad) > 1e-6 and wheelbase > 1e-6:
                angular = event.speed * math.tan(steering_rad) / wheelbase
            with self._lock:
                self._state["linear_speed"] = float(event.speed)
                self._state["angular_speed"] = angular
                self._state["steering_angle"] = float(event.steering_angle)
                self._timed_action = {
                    "kind": "motion",
                    "deadline": time.time() + max(0.0, float(event.duration)),
                    "steering_angle": float(event.steering_angle),
                }
            self._set_last_command("motion")
            self._publish_state()
            self._publish_chassis_status()
        except Exception as exc:
            self.eventBus.publish(MotionErrorEvent(
                source=self.module_name,
                error_type="SIMULATION_MOTION_FAILED",
                error_message=str(exc),
            ))

    def _on_puppy_stance(self, event: PuppyStanceEvent) -> None:
        if not self._simulation_active() or self._platform_key != "dog":
            return
        with self._lock:
            self._dog_state.update({
                "height": float(event.height),
                "pitch": float(event.pitch),
                "roll": float(event.roll),
                "x_shift": float(event.x_shift),
                "last_action": "stance",
                "last_action_time": time.time(),
            })
        self._set_last_command("dog:stance")
        self._publish_state()

    def _on_puppy_gait(self, event: PuppyGaitEvent) -> None:
        if not self._simulation_active() or self._platform_key != "dog":
            return
        with self._lock:
            self._dog_state["gait"] = event.gait_name
            self._dog_state["last_action"] = "gait"
            self._dog_state["last_action_time"] = time.time()
        self._set_last_command(f"dog:gait:{event.gait_name}")
        self._publish_state()

    def _on_puppy_action(self, event: PuppyActionEvent) -> None:
        if not self._simulation_active() or self._platform_key != "dog":
            return
        with self._lock:
            self._dog_state["action"] = event.action_name
            self._dog_state["last_action"] = "action"
            self._dog_state["last_action_time"] = time.time()
        self._set_last_command(f"dog:action:{event.action_name}")
        self._publish_state()

    def _on_puppy_arm(self, event: PuppyArmEvent) -> None:
        if not self._simulation_active() or self._platform_key != "dog":
            return
        with self._lock:
            self._dog_state["arm"] = {
                "x": float(event.x),
                "y": float(event.y),
                "z": float(event.z),
                "duration": int(event.duration),
            }
            self._dog_state["last_action"] = "arm"
            self._dog_state["last_action_time"] = time.time()
        self._set_last_command("dog:arm")
        self._publish_state()

    def _on_puppy_go_home(self, event: PuppyGoHomeEvent) -> None:
        if not self._simulation_active() or self._platform_key != "dog":
            return
        with self._lock:
            self._dog_state = self._default_dog_state()
            self._dog_state["last_action"] = "home"
            self._dog_state["last_action_time"] = time.time()
        self._set_last_command("dog:home")
        self._publish_state()

    def _on_puppy_self_balance(self, event: PuppySelfBalanceEvent) -> None:
        if not self._simulation_active() or self._platform_key != "dog":
            return
        with self._lock:
            self._dog_state["self_balance"] = bool(event.enabled)
            self._dog_state["last_action"] = "self_balance"
            self._dog_state["last_action_time"] = time.time()
        self._set_last_command(f"dog:self_balance:{int(event.enabled)}")
        self._publish_state()

    def _on_buzzer(self, event: BuzzerEvent) -> None:
        if not self._simulation_active():
            return
        with self._lock:
            self._peripherals["buzzer"] = {
                "frequency": int(event.frequency),
                "duration": float(event.duration),
                "timestamp": time.time(),
            }
        self._set_last_command("peripheral:buzzer")
        self._publish_state()

    def _on_led(self, event: LEDEvent) -> None:
        if not self._simulation_active():
            return
        with self._lock:
            self._peripherals["led"] = {
                "on": bool(event.on),
                "blink": bool(event.blink),
                "on_time": float(event.on_time),
                "off_time": float(event.off_time),
                "repeat": int(event.repeat),
                "led_id": int(event.led_id),
            }
        self._set_last_command("peripheral:led")
        self._publish_state()

    def _on_rgb(self, event: RGBEvent) -> None:
        if not self._simulation_active():
            return
        with self._lock:
            self._peripherals["rgb"] = copy.deepcopy(event.colors or [])
        self._set_last_command("peripheral:rgb")
        self._publish_state()

    def _on_oled(self, event: OLEDEvent) -> None:
        if not self._simulation_active():
            return
        with self._lock:
            lines = dict(self._peripherals.get("oled", {}))
            lines[int(event.line)] = event.text
            self._peripherals["oled"] = lines
        self._set_last_command("peripheral:oled")
        self._publish_state()

    def _on_sensor_request(self, event: SensorRequestEvent) -> None:
        if not self._simulation_active():
            return
        imu = None
        battery = None
        with self._lock:
            if event.sensor_type in ("imu", "all"):
                imu = (0.0, 0.0, 1.0, 0.0, 0.0, self._state["angular_speed"])
            if event.sensor_type in ("battery", "all"):
                battery = self._battery_mv
        self.eventBus.publish(SensorDataEvent(
            source=self.module_name,
            imu=imu,
            battery_mv=battery,
        ))

    def _on_sim_odometry(self, event: SimulationOdometryEvent) -> None:
        if not self._simulation_active():
            return
        self.inject_odometry(
            x=event.x,
            y=event.y,
            theta=event.theta,
            linear_speed=event.linear_speed,
            angular_speed=event.angular_speed,
        )

    def _on_sim_lidar(self, event: SimulationLidarEvent) -> None:
        if not self._simulation_active():
            return
        self.inject_lidar(
            ranges=event.ranges,
            angle_min=event.angle_min,
            angle_increment=event.angle_increment,
        )

    def _start_worker(self) -> None:
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._worker_loop,
            name="simulation-runtime",
            daemon=True,
        )
        self._thread.start()

    def _stop_worker(self) -> None:
        self._running = False
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None

    def _worker_loop(self) -> None:
        interval = 1.0 / self._update_rate
        last_time = time.time()
        while self._running and not self._stop_event.is_set():
            self._stop_event.wait(timeout=interval)
            if self._stop_event.is_set():
                break
            now = time.time()
            dt = max(0.0, now - last_time)
            last_time = now
            if not self._simulation_active():
                continue
            self._step_simulation(dt, now)

    def _step_simulation(self, dt: float, now: float) -> None:
        if dt <= 0:
            return
        with self._lock:
            self._update_timed_action_locked(now)
            self._integrate_pose_locked(dt)
            collided = self._check_collision_locked()
            self._state["collided"] = collided
        self._publish_state()
        self._publish_odometry()
        if now - self._last_lidar_ts >= (1.0 / self._lidar_rate):
            self._last_lidar_ts = now
            self._publish_lidar()
        if collided and now - self._last_collision_ts >= 1.0:
            self._last_collision_ts = now
            self.eventBus.publish(ObstacleDetectedEvent(
                source=self.module_name,
                distance=0.0,
                angle=0.0,
                obstacle_count=1,
            ))

    def _update_timed_action_locked(self, now: float) -> None:
        if not self._timed_action:
            return
        deadline = float(self._timed_action.get("deadline", 0.0))
        if deadline <= 0 or now < deadline:
            return

        kind = self._timed_action.get("kind", "")
        action_name = self._timed_action.get("action", "")
        steering_angle = float(self._timed_action.get("steering_angle", 0.0))
        self._stop_motion_locked(emergency=False)
        self._timed_action = None
        self.stateStore.set(KEY_CHASSIS_PRESET_ACTION, "")

        if kind == "preset" and action_name:
            self.eventBus.publish(ChassisPresetActionCompleteEvent(
                source=self.module_name,
                action=action_name,
                success=True,
                actual_duration=0.0,
            ))
        elif kind == "motion":
            self.eventBus.publish(MotionCompleteEvent(
                source=self.module_name,
                success=True,
                actual_angle=steering_angle,
                actual_duration=0.0,
            ))

    def _integrate_pose_locked(self, dt: float) -> None:
        linear = float(self._state["linear_speed"])
        angular = float(self._state["angular_speed"])
        theta = float(self._state["theta"])

        if abs(linear) < 1e-6 and abs(angular) < 1e-6:
            return

        if self._platform_key == "car":
            steering = self._compute_steering_angle(linear, angular)
            wheelbase = max(1e-6, float(self._platform_specs["car"]["wheelbase"]))
            self._state["steering_angle"] = steering
            dx = linear * math.cos(theta) * dt
            dy = linear * math.sin(theta) * dt
            if abs(linear) > 1e-6:
                dtheta = (linear / wheelbase) * math.tan(steering) * dt
            else:
                dtheta = angular * dt
        else:
            self._state["steering_angle"] = 0.0
            dx = linear * math.cos(theta) * dt
            dy = linear * math.sin(theta) * dt
            dtheta = angular * dt

        self._state["x"] += dx
        self._state["y"] += dy
        self._state["theta"] = math.atan2(
            math.sin(theta + dtheta),
            math.cos(theta + dtheta),
        )

    def _check_collision_locked(self) -> bool:
        body_length = float(self._platform_specs[self._platform_key]["body_length"])
        body_width = float(self._platform_specs[self._platform_key]["body_width"])
        hw = body_length / 2.0
        hh = body_width / 2.0
        theta = self._state["theta"]
        x = self._state["x"]
        y = self._state["y"]

        corners = [(hw, hh), (hw, -hh), (-hw, -hh), (-hw, hh)]
        rotated = []
        for px, py in corners:
            rotated.append((
                x + px * math.cos(theta) - py * math.sin(theta),
                y + px * math.sin(theta) + py * math.cos(theta),
            ))

        for obs in self._obstacles:
            if obs.get("type") == "circle":
                ox = float(obs["x"])
                oy = float(obs["y"])
                radius = float(obs["radius"])
                for cx, cy in rotated:
                    if math.hypot(cx - ox, cy - oy) <= radius:
                        return True
            else:
                min_x = float(obs["x"]) - float(obs["width"]) / 2.0
                max_x = float(obs["x"]) + float(obs["width"]) / 2.0
                min_y = float(obs["y"]) - float(obs["height"]) / 2.0
                max_y = float(obs["y"]) + float(obs["height"]) / 2.0
                for cx, cy in rotated:
                    if min_x <= cx <= max_x and min_y <= cy <= max_y:
                        return True
        return False

    def _publish_state(self, reset_pose: bool = False) -> None:
        with self._lock:
            self.stateStore.set(KEY_SIM_ACTIVE, self._simulation_active())
            self.stateStore.set(KEY_SIM_PLATFORM, self._platform_key)
            self.stateStore.set(KEY_SIM_POSE_X, self._state["x"])
            self.stateStore.set(KEY_SIM_POSE_Y, self._state["y"])
            self.stateStore.set(KEY_SIM_POSE_THETA, self._state["theta"])
            self.stateStore.set(KEY_SIM_LINEAR_SPEED, self._state["linear_speed"])
            self.stateStore.set(KEY_SIM_ANGULAR_SPEED, self._state["angular_speed"])
            self.stateStore.set(KEY_SIM_STEERING_ANGLE, self._state["steering_angle"])
            self.stateStore.set(KEY_SIM_COLLIDED, self._state["collided"])
            self.stateStore.set(KEY_SIM_OBSTACLES, copy.deepcopy(self._obstacles))
            self.stateStore.set(KEY_SIM_DOG_STATE, copy.deepcopy(self._dog_state))
            self.stateStore.set(KEY_SIM_PERIPHERALS, copy.deepcopy(self._peripherals))

            chassis_state = STATE_CHASSIS_IDLE
            if abs(self._state["linear_speed"]) > 0.01 or abs(self._state["angular_speed"]) > 0.01:
                chassis_state = STATE_CHASSIS_TURNING if abs(self._state["angular_speed"]) > 0.01 else STATE_CHASSIS_MOVING

            if self.stateStore.get(KEY_CHASSIS_STATE) != STATE_CHASSIS_EMERGENCY_STOP:
                self.stateStore.set(KEY_CHASSIS_STATE, chassis_state)
            self.stateStore.set(KEY_CHASSIS_CURRENT_LINEAR_SPEED, self._state["linear_speed"])
            self.stateStore.set(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, self._state["angular_speed"])
            self.stateStore.set(KEY_CHASSIS_TARGET_LINEAR_SPEED, self._state["linear_speed"])
            self.stateStore.set(KEY_CHASSIS_TARGET_ANGULAR_SPEED, self._state["angular_speed"])
            self.stateStore.set(KEY_CHASSIS_ODOM_X, self._state["x"])
            self.stateStore.set(KEY_CHASSIS_ODOM_Y, self._state["y"])
            self.stateStore.set(KEY_CHASSIS_ODOM_YAW, self._state["theta"])
            self.stateStore.set(KEY_CHASSIS_ODOM_LINEAR_SPEED, self._state["linear_speed"])
            self.stateStore.set(KEY_CHASSIS_ODOM_ANGULAR_SPEED, self._state["angular_speed"])
            self.stateStore.set(KEY_CHASSIS_IMU_DATA, (
                0.0,
                0.0,
                1.0,
                0.0,
                0.0,
                self._state["angular_speed"],
            ))
            self.stateStore.set(KEY_CHASSIS_BATTERY_MV, self._battery_mv)
            if reset_pose:
                self.stateStore.set(KEY_CHASSIS_PRESET_ACTION, "")

    def _publish_odometry(self) -> None:
        with self._lock:
            self.eventBus.publish(OdometryUpdateEvent(
                source=self.module_name,
                x=self._state["x"],
                y=self._state["y"],
                yaw=self._state["theta"],
                linear_speed=self._state["linear_speed"],
                angular_speed=self._state["angular_speed"],
            ))

    def _publish_lidar(self) -> None:
        with self._lock:
            scan_points = self._build_lidar_scan_locked()
        self.eventBus.publish(LidarScanEvent(
            source=self.module_name,
            scan_points=scan_points,
            scan_time=time.time(),
        ))

    def _publish_chassis_status(self, emergency: bool = False) -> None:
        state = STATE_CHASSIS_EMERGENCY_STOP if emergency else self.stateStore.get(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)
        self.eventBus.publish(ChassisStatusEvent(
            source=self.module_name,
            state=state,
            linear_speed=float(self.stateStore.get(KEY_CHASSIS_CURRENT_LINEAR_SPEED, 0.0)),
            angular_speed=float(self.stateStore.get(KEY_CHASSIS_CURRENT_ANGULAR_SPEED, 0.0)),
        ))

    def _build_lidar_scan_locked(self) -> List[Tuple[float, float, int]]:
        scan_points: List[Tuple[float, float, int]] = []
        num_rays = int(round(360.0 / self._lidar_angle_increment_deg))
        for i in range(num_rays):
            angle = math.radians(i * self._lidar_angle_increment_deg)
            distance = self._cast_single_ray_locked(
                self._state["x"],
                self._state["y"],
                self._state["theta"] + angle,
            )
            scan_points.append((angle, distance, 100))
        return scan_points

    def _cast_single_ray_locked(self, ox: float, oy: float, angle: float) -> float:
        dx = math.cos(angle)
        dy = math.sin(angle)
        min_dist = self._lidar_range_max
        for obs in self._obstacles:
            if obs.get("type") == "circle":
                dist = self._ray_circle_intersect(ox, oy, dx, dy, obs)
            else:
                dist = self._ray_rect_intersect(ox, oy, dx, dy, obs)
            if 0.0 < dist < min_dist:
                min_dist = dist
        return min_dist

    def _ray_rect_intersect(self, ox: float, oy: float, dx: float, dy: float,
                            rect: Dict[str, Any]) -> float:
        min_x = float(rect["x"]) - float(rect["width"]) / 2.0
        max_x = float(rect["x"]) + float(rect["width"]) / 2.0
        min_y = float(rect["y"]) - float(rect["height"]) / 2.0
        max_y = float(rect["y"]) + float(rect["height"]) / 2.0

        t_min = 0.0
        t_max = self._lidar_range_max
        for p, q in (
            (-dx, ox - min_x),
            (dx, max_x - ox),
            (-dy, oy - min_y),
            (dy, max_y - oy),
        ):
            if abs(p) < 1e-9:
                if q < 0:
                    return self._lidar_range_max
                continue
            t = q / p
            if p < 0:
                t_min = max(t_min, t)
            else:
                t_max = min(t_max, t)
            if t_min > t_max:
                return self._lidar_range_max
        return t_min if t_min > 0 else self._lidar_range_max

    def _ray_circle_intersect(self, ox: float, oy: float, dx: float, dy: float,
                              circle: Dict[str, Any]) -> float:
        fx = ox - float(circle["x"])
        fy = oy - float(circle["y"])
        radius = float(circle["radius"])
        b = 2.0 * (dx * fx + dy * fy)
        c = (fx * fx + fy * fy) - radius * radius
        delta = b * b - 4.0 * c
        if delta < 0:
            return self._lidar_range_max
        t1 = (-b - math.sqrt(delta)) / 2.0
        t2 = (-b + math.sqrt(delta)) / 2.0
        if t1 > 0:
            return t1
        if t2 > 0:
            return t2
        return self._lidar_range_max

    def _translate_preset_action(self, event: ChassisPresetActionEvent) -> Tuple[float, float]:
        spec = self._platform_specs.get(self._platform_key, self._platform_specs["car"])
        default_linear = float(spec["default_linear_speed"])
        turn_angular = float(spec["turn_angular_speed"])
        arc_angular = float(spec["arc_angular_speed"])
        speed_step = float(spec["speed_step"])
        min_rotate_linear = float(spec["min_linear_for_rotate"])

        speed = float(event.speed) if event.speed > 0 else default_linear
        linear = 0.0
        angular = 0.0

        if event.action == ACTION_FORWARD:
            linear = speed
        elif event.action == ACTION_BACKWARD:
            linear = -speed
        elif event.action == ACTION_TURN_LEFT:
            linear = speed * 0.5
            angular = -turn_angular
        elif event.action == ACTION_TURN_RIGHT:
            linear = speed * 0.5
            angular = turn_angular
        elif event.action == ACTION_ROTATE_LEFT:
            linear = 0.0 if self._platform_key == "dog" else min_rotate_linear
            angular = -turn_angular
        elif event.action == ACTION_ROTATE_RIGHT:
            linear = 0.0 if self._platform_key == "dog" else min_rotate_linear
            angular = turn_angular
        elif event.action == ACTION_ARC_LEFT:
            linear = speed
            angular = -arc_angular
        elif event.action == ACTION_ARC_RIGHT:
            linear = speed
            angular = arc_angular
        elif event.action == ACTION_SPEED_UP:
            current = abs(float(self._state["linear_speed"]))
            direction = 1.0 if self._state["linear_speed"] >= 0 else -1.0
            linear = direction * min(current + speed_step, float(spec["max_linear_speed"]))
            angular = float(self._state["angular_speed"])
        elif event.action == ACTION_SLOW_DOWN:
            current = abs(float(self._state["linear_speed"]))
            direction = 1.0 if self._state["linear_speed"] >= 0 else -1.0
            linear = direction * max(current - speed_step, 0.0)
            angular = float(self._state["angular_speed"])
        return linear, angular

    def _compute_steering_angle(self, linear_speed: float, angular_speed: float) -> float:
        if self._platform_key != "car":
            return 0.0
        wheelbase = max(1e-6, float(self._platform_specs["car"]["wheelbase"]))
        max_steering = float(self._platform_specs["car"]["max_steering_angle"])
        if abs(linear_speed) < 1e-6:
            if abs(angular_speed) < 1e-6:
                return 0.0
            return math.copysign(max_steering, angular_speed)
        steering = math.atan((wheelbase * angular_speed) / linear_speed)
        return max(-max_steering, min(max_steering, steering))

    def _stop_motion_locked(self, emergency: bool) -> None:
        self._state["linear_speed"] = 0.0
        self._state["angular_speed"] = 0.0
        self._state["steering_angle"] = 0.0
        self.stateStore.set(
            KEY_CHASSIS_STATE,
            STATE_CHASSIS_EMERGENCY_STOP if emergency else STATE_CHASSIS_IDLE,
        )

    def _reset_pose_locked(self) -> None:
        self._state.update({
            "x": 0.0,
            "y": 0.0,
            "theta": 0.0,
            "linear_speed": 0.0,
            "angular_speed": 0.0,
            "steering_angle": 0.0,
            "collided": False,
        })
        self.stateStore.set(KEY_CHASSIS_STATE, STATE_CHASSIS_IDLE)

    def _default_dog_state(self) -> Dict[str, Any]:
        dog_spec = self._platform_specs.get("dog", {})
        return {
            "gait": dog_spec.get("default_gait", "fast"),
            "height": dog_spec.get("default_height", -10.0),
            "pitch": dog_spec.get("default_pitch", 0.0),
            "roll": 0.0,
            "x_shift": dog_spec.get("default_x_shift", -0.5),
            "action": "",
            "self_balance": False,
            "last_action": "",
            "last_action_time": 0.0,
        }

    def _default_peripherals(self) -> Dict[str, Any]:
        return {
            "buzzer": {"frequency": 0, "duration": 0.0, "timestamp": 0.0},
            "led": {"on": False, "blink": False, "on_time": 0.0, "off_time": 0.0, "repeat": 0, "led_id": 1},
            "rgb": [],
            "oled": {},
        }

    def _load_platform_specs(self) -> Dict[str, Dict[str, Any]]:
        car = {
            "wheelbase": 0.145,
            "track_width": 0.133,
            "body_length": 0.175,
            "body_width": 0.133,
            "max_linear_speed": 0.6,
            "max_angular_speed": 1.0,
            "max_steering_angle": math.radians(29.0),
            "default_linear_speed": 0.3,
            "turn_angular_speed": 0.7,
            "arc_angular_speed": 0.3,
            "speed_step": 0.1,
            "min_linear_for_rotate": 0.05,
        }
        dog = {
            "wheelbase": 0.20,
            "track_width": 0.15,
            "body_length": 0.20,
            "body_width": 0.15,
            "max_linear_speed": 0.3,
            "max_angular_speed": 1.0,
            "max_steering_angle": 0.0,
            "default_linear_speed": 0.15,
            "turn_angular_speed": 0.5,
            "arc_angular_speed": 0.25,
            "speed_step": 0.05,
            "min_linear_for_rotate": 0.0,
            "default_gait": "fast",
            "default_height": -10.0,
            "default_pitch": 0.0,
            "default_x_shift": -0.5,
        }

        config_mgr = self.get_config_manager()
        if config_mgr:
            try:
                controller_cfg = config_mgr.load("controller")
                geometry = controller_cfg.get("geometry", {})
                limits = controller_cfg.get("limits", {})
                presets = controller_cfg.get("presets", {})
                car.update({
                    "wheelbase": float(geometry.get("wheelbase", car["wheelbase"])),
                    "track_width": float(geometry.get("track_width", car["track_width"])),
                    "body_length": max(0.175, float(geometry.get("wheelbase", car["wheelbase"])) + 0.03),
                    "body_width": float(geometry.get("track_width", car["body_width"])),
                    "max_linear_speed": float(limits.get("max_linear_speed", car["max_linear_speed"])),
                    "max_angular_speed": float(limits.get("max_angular_speed", car["max_angular_speed"])),
                    "max_steering_angle": math.radians(float(limits.get("max_steering_angle", 29.0))),
                    "default_linear_speed": float(presets.get("default_linear_speed", car["default_linear_speed"])),
                    "turn_angular_speed": float(presets.get("turn_angular_speed", car["turn_angular_speed"])),
                    "arc_angular_speed": float(presets.get("arc_angular_speed", car["arc_angular_speed"])),
                    "speed_step": float(presets.get("speed_step", car["speed_step"])),
                    "min_linear_for_rotate": float(presets.get("min_linear_for_rotate", car["min_linear_for_rotate"])),
                })
            except Exception as exc:
                self.logger.debug(f"加载小车仿真配置失败: {exc}")

            try:
                dog_cfg = config_mgr.load("controller_quadruped")
                geometry = dog_cfg.get("geometry", {})
                limits = dog_cfg.get("limits", {})
                presets = dog_cfg.get("presets", {})
                default_stance_key = dog_cfg.get("default_stance", "stand")
                default_stance = dog_cfg.get("stances", {}).get(default_stance_key, {})
                dog.update({
                    "body_length": float(geometry.get("body_length", dog["body_length"])),
                    "body_width": float(geometry.get("body_width", dog["body_width"])),
                    "max_linear_speed": float(limits.get("max_linear_speed", dog["max_linear_speed"])),
                    "max_angular_speed": float(limits.get("max_angular_speed", dog["max_angular_speed"])),
                    "default_linear_speed": float(presets.get("default_linear_speed", dog["default_linear_speed"])),
                    "turn_angular_speed": float(presets.get("turn_angular_speed", dog["turn_angular_speed"])),
                    "arc_angular_speed": float(presets.get("arc_angular_speed", dog["arc_angular_speed"])),
                    "speed_step": float(presets.get("speed_step", dog["speed_step"])),
                    "default_gait": dog_cfg.get("default_gait", dog["default_gait"]),
                    "default_height": float(default_stance.get("height", dog["default_height"])),
                    "default_pitch": float(default_stance.get("pitch", dog["default_pitch"])),
                    "default_x_shift": float(default_stance.get("x_shift", dog["default_x_shift"])),
                })
            except Exception as exc:
                self.logger.debug(f"加载小狗仿真配置失败: {exc}")

        specs = {
            "car": car,
            "dog": dog,
            "test": copy.deepcopy(car),
        }
        specs["test"].update({
            "body_length": 0.20,
            "body_width": 0.20,
            "max_linear_speed": 1.0,
            "max_angular_speed": 2.0,
            "max_steering_angle": math.radians(35.0),
        })
        return specs

    def _sync_platform_states(self, active: Optional[bool] = None,
                              platform_key: Optional[str] = None) -> None:
        physical = self.get_physical_platform()
        sim_active = self._simulation_active() if active is None else bool(active)
        key = platform_key or self._platform_key
        effective = physical if not sim_active else PLATFORM_KEY_TO_CONST.get(key, physical)

        self.stateStore.set(KEY_SYSTEM_PHYSICAL_PLATFORM, physical)
        self.stateStore.set(KEY_SYSTEM_EFFECTIVE_PLATFORM, effective)
        self.stateStore.set(KEY_SYSTEM_PLATFORM, effective)

    def _simulation_active(self) -> bool:
        return bool(self.stateStore.get(KEY_SYSTEM_SIMULATION_MODE, False))

    def _set_last_command(self, command: str) -> None:
        self.stateStore.set(KEY_SIM_LAST_COMMAND, command)
        self.stateStore.set("teleop.last_command", command)


__all__ = ["SimulationRuntime"]
