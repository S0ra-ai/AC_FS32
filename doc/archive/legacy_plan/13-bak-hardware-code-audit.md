# 13 - bak Hardware Code Audit

## Rule

Hardware capability is code-truth based:

1. A capability is assumed present only when `bak\` contains driver, launch, message, service, or application code for it.
2. If `bak\` has no code path, do not plan production behavior that depends on that hardware.
3. If hardware documentation later proves a missing capability, add code/config support first and update this audit.
4. Do not use mock/simulation data to satisfy a hardware capability.

## Confirmed by `bak\car`

| Capability | Status from code | Evidence |
|---|---|---|
| 2D LiDAR scan | Present | `bak\car\src\peripherals\launch\lidar.launch.py` selects MS200/LD19 and publishes scan topics; `include\ldlidar_LD19.launch.py` and `include\sllidar_a1.launch.py` define real serial LiDAR nodes; `app\app\lidar_controller.py` consumes `LaserScan`. |
| LiDAR obstacle response | Present | `bak\car\src\app\app\lidar_controller.py` implements modes 0-3, threshold checks, scan angle filtering, and velocity commands. |
| LiDAR odometry / scan matching | Present | `bak\car\src\driver\controller\launch\rf2o_laser_odometry.launch.py` runs `rf2o_laser_odometry_node` from `/scan_raw` to `/odom_rf2o`. |
| IMU | Present | `bak\car\src\driver\ros_robot_controller\ros_robot_controller\ros_robot_controller_node.py` publishes `~/imu_raw`; SDK `get_imu()` returns ax/ay/az/gx/gy/gz. |
| EKF localization input | Present | `bak\car\src\driver\controller\launch\controller.launch.py` starts IMU filter, odom publisher, and `robot_localization` EKF. |
| Command-integrated odometry | Present | `bak\car\src\driver\controller\controller\odom_publisher_node.py` integrates commanded `linear_x` and `angular_z` into `odom_raw`. |
| RGB/depth camera | Present | `bak\car\src\peripherals\launch\depth_camera.launch.py` selects `ascamera`; `include\ascamera.launch.py` configures RGB/depth 640x480 at 15 FPS and point cloud. |
| Camera object perception reference | Present | `bak\car\src\yolov5_ros2\yolov5_ros2\yolo_detect.py` references camera image topic and object detection. |
| Battery voltage | Present | SDK `get_battery()` returns system voltage; controller node publishes `~/battery` as `UInt16`. |
| Board buttons | Present | SDK `get_button()` and controller node publish button events. |
| STM32 gamepad | Present | SDK `get_gamepad()` maps axes/buttons; controller node publishes `~/joy`. |
| SBUS receiver | Present | SDK `get_sbus()` and controller node publish `~/sbus`. |
| PWM servo state | Present | SDK reads PWM servo position/offset; ROS messages/services expose PWM servo state. |
| Bus servo state | Present | SDK reads bus servo id, position, offset, voltage, temperature, limits, and torque state; ROS services expose bus servo state. |
| Ackermann kinematics | Present | `bak\car\src\driver\controller\controller\ackermann.py` defines wheelbase, track width, wheel diameter, steering conversion, and motor RPS conversion. |
| Motor command | Present | SDK `set_motor_speed()` and `ros_robot_controller_msgs\msg\MotorState.msg` command motor `id` and `rps`. |

## Not confirmed by `bak\car`

These must not be treated as present until real code/config is added or hardware docs are supplied and implemented:

| Capability | Code-truth decision | Reason |
|---|---|---|
| True wheel encoder feedback | Not confirmed | `odom_publisher_node.py` integrates commanded velocity; no encoder message/SDK getter was found. |
| DC motor current feedback | Not confirmed | Motor message is command-only (`id`, `rps`); SDK has no motor-current getter. |
| Direct stall/堵转 sensor | Not confirmed | No explicit stall/current feedback path found. Stuck detection must be inferred from localization/progress mismatch and obstacle state. |
| Dedicated cliff/drop sensor | Not confirmed | No cliff/drop message, SDK getter, or launch file found. |
| Dedicated bumper/collision switch | Not confirmed | Board button exists, but no bumper/collision-specific code path was found. |
| Ultrasonic/ToF hazard sensor | Not confirmed | No ultrasonic/ToF launch, driver, or message path found. |
| Battery percentage/SOC | Not confirmed | Code provides voltage; percentage must be estimated or configured separately. |
| Charging dock homing | Not confirmed | No dock/beacon/charger alignment code found. First version returns near start pose, not to a charger. |

## Planning consequences

1. Localization should be planned as command odometry + IMU/EKF + LiDAR scan matching, not wheel encoder odometry.
2. Exploration and navigation safety can rely on LiDAR, depth camera where integrated, local pose quality, and progress/stuck inference.
3. Unknown hazards should be marked no-go because dedicated cliff/bumper/ToF sensors are not confirmed.
4. Motor stall detection should be implemented as inferred stuck detection, not current-based detection.
5. Low-battery behavior can use voltage thresholds first; SOC percentage requires later calibration or additional code.
6. Return behavior is "return near start pose" in the first version; charging dock support is later work unless code/hardware support is added.
7. User-facing and Monitor pages must show unavailable states for unconfirmed hardware capabilities instead of pretending they exist.
