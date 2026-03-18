# 命令参考

## 移动指令

### forward - 前进
小车向前移动，默认速度 0.2 m/s。

### backward - 后退
小车向后移动，默认速度 -0.2 m/s。

### turn_left - 左转
小车原地左转，默认角速度 -0.5 rad/s。

### turn_right - 右转
小车原地右转，默认角速度 0.5 rad/s。

### stop - 停止
立即停止小车所有运动。

## 追踪指令

### object_tracking(color) - 颜色追踪
启动颜色追踪模式，追踪指定颜色的物体。
- 参数：color — 颜色名称（英文），如 red, green, blue, yellow, black, white
- 示例：object_tracking('red')

### line_following(color) - 巡线
启动巡线模式，沿指定颜色的线条行驶。
- 参数：color — 线条颜色（英文），如 black, white
- 示例：line_following('black')

### stop_tracking - 停止追踪
停止当前的颜色追踪或巡线操作。

## 跟随指令

### follow_person() - 人员跟随
启动人员跟随模式，检测并跟随最近的人。

### stop_follow - 停止跟随
停止人员跟随。

## 灯光指令

### (R, G, B) - RGB 灯控制
设置 RGB LED 灯颜色。
- 参数：R, G, B 分量，范围 0-255
- 常用值：
  - 红灯：(255, 0, 0)
  - 绿灯：(0, 255, 0)
  - 蓝灯：(0, 0, 255)
  - 关灯：(0, 0, 0)
  - 白灯：(255, 255, 255)
