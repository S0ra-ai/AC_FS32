# 预制指令集

> **状态**: ✅ 已实现（v1.2.0）  
> **创建**: 2025/01  
> **更新**: 2026/03/19  
> **关联**: system_upgrade_plan.md, frontend_conversation.md

---

## 1. 概述

车/狗平台预制标准化指令集，当前共计 **46 条**指令：
- 可由语音/文字触发（本地关键词匹配 + LLM 理解）
- 可由前端对话系统下发（在线 LLM → 工作流编排 → MQTT）
- 映射到 EventBus 事件，由对应子模块执行
- 有统一的参数格式和反馈机制（ActionResultEvent）

**实现文件**:
- 指令注册: `config/llm_agent.json` → `action_registry`
- 关键词匹配: `src/sub/llm_agent/keyword_matcher.py`
- 动作分发: `src/sub/llm_agent/action_dispatcher.py`

---

## 2. 通用指令（车/狗共用）

### 2.1 运动控制

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `move_forward` | 前进、往前走、向前 | ChassisMoveEvent | speed: float, duration?: float | 前进移动 |
| `move_backward` | 后退、往后退 | ChassisMoveEvent | speed: float (负), duration?: float | 后退移动 |
| `turn_left` | 左转、往左转 | ChassisMoveEvent | angular: float | 左转 |
| `turn_right` | 右转、往右转 | ChassisMoveEvent | angular: float | 右转 |
| `stop` | 停、停止、别动、刹车 | BrakeEvent | — | 紧急停止 |
| `set_speed` | 速度设为X | ChassisMoveEvent | speed: float | 设置速度 |

### 2.2 跟随与导航

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `follow_person` | 跟着我、跟随我 | FollowStartEvent | — | 开始跟随人 |
| `stop_follow` | 别跟了、停止跟随 | FollowStopEvent | — | 停止跟随 |
| `start_mapping` | 建图、开始建地图 | SlamStartEvent | mode?: string | 开始 SLAM 建图 |
| `stop_mapping` | 停止建图 | SlamStopEvent | save?: bool | 停止建图 |
| `navigate_to` | 导航到X | NavigateToEvent | x: float, y: float | 自主导航 |
| `go_home` | 回家、返回起点 | NavigateToEvent | target: "home" | 返回起点 |
| `start_patrol` | 开始巡逻 | PatrolStartEvent | waypoints?: list | 巡逻模式 |
| `stop_patrol` | 停止巡逻 | PatrolStopEvent | — | 停止巡逻 |

### 2.3 避障

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `enable_obstacle_avoidance` | 打开避障、开启避障 | LidarModeEvent | mode: "avoid" | 启用避障 |
| `disable_obstacle_avoidance` | 关闭避障 | LidarModeEvent | mode: "disabled" | 关闭避障 |

### 2.4 感知与视觉

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `detect_objects` | 识别物体、看看周围 | YoloDetectEvent | — | 物体检测 |
| `track_object` | 追踪X | TrackObjectEvent | target: string | 目标追踪 |
| `stop_tracking` | 停止追踪 | TrackStopEvent | — | 停止追踪 |

### 2.5 校准

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `calibrate_imu` | 校准陀螺仪、校准IMU | CalibrateIMUEvent | — | IMU 校准 |
| `calibrate_speed` | 校准速度 | CalibrateSpeedEvent | — | 线速度校准 |
| `calibrate_steering` | 校准转向 | CalibrateSteeringEvent | — | 角速度校准 |
| `calibrate_servo` | 校准舵机 | CalibrateServoEvent | servo_id: int | 舵机中位校准 |

### 2.6 外设控制

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `buzzer` | 响一下、蜂鸣器 | BuzzerEvent | freq?: int, duration?: float | 蜂鸣器 |
| `led_on` | 开灯 | LEDEvent | on: true | LED 开 |
| `led_off` | 关灯 | LEDEvent | on: false | LED 关 |
| `set_rgb` | 灯光变X色 | RGBEvent | r: int, g: int, b: int | RGB 灯 |
| `display_text` | 显示X | OLEDEvent | line: int, text: str | OLED 文字 |

### 2.7 系统

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `system_status` | 系统状态、电池多少 | — (查询) | — | 返回系统信息 |
| `restart_module` | 重启X模块 | SubmoduleRestartEvent | module: str | 重启子模块 |
| `shutdown` | 关机 | SystemShutdownRequestEvent | — | 系统关机 |
| `set_wakeup_word` | 设置唤醒词为X | WakeupWordConfigEvent | word: str | 修改唤醒词 |

---

## 3. 小车专用指令

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `car_drift` | 漂移 | CarDriftEvent | angle: float | 漂移转弯 |
| `car_line_follow` | 巡线、沿线走 | LineFollowStartEvent | — | 巡线模式 |
| `car_stop_line_follow` | 停止巡线 | LineFollowStopEvent | — | 停止巡线 |

---

## 4. 小狗专用指令

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `dog_sit` | 坐下 | DogActionEvent | action: "sit" | 坐下 |
| `dog_stand` | 站起来、起立 | DogActionEvent | action: "stand" | 站立 |
| `dog_lie_down` | 趴下 | DogActionEvent | action: "lie_down" | 趴下 |
| `dog_shake_hand` | 握手 | DogActionEvent | action: "shake_hand" | 握手 |
| `dog_wave` | 招手、挥手 | DogActionEvent | action: "wave" | 挥手 |
| `dog_bow` | 鞠躬 | DogActionEvent | action: "bow" | 鞠躬 |
| `dog_stretch` | 伸懒腰 | DogActionEvent | action: "stretch" | 伸展 |
| `dog_push_up` | 做俯卧撑 | DogActionEvent | action: "push_up" | 俯卧撑 |
| `dog_twist` | 扭身 | DogActionEvent | action: "twist" | 扭身 |
| `dog_set_gait` | 切换步态为X | DogGaitEvent | gait: str | 切换步态 |
| `dog_set_height` | 身体高度设为X | DogHeightEvent | height: float | 调整身高 |
| `dog_calibrate_servo` | 校准腿部舵机 | DogCalibrateEvent | leg?: int | 舵机校准 |

---

## 4.5 健身运动

| 指令 ID | 语音触发词 | 事件 | 参数 | 说明 |
|---------|-----------|------|------|------|
| `start_situp` | 仰卧起坐、做仰卧起坐、开始仰卧起坐 | SitupStartEvent | duration?: float (默认60s) | 开始仰卧起坐计数 |
| `stop_exercise` | 停止运动、运动结束、不做了 | ExerciseStopEvent | — | 停止当前运动 |
| `query_exercise` | 运动记录、查询运动、今天做了多少 | — (查询) | date?: str, type?: str | 查询运动记录 |

---

## 5. 指令配置格式

指令定义存放在 `config/llm_agent.json` 的 `action_registry` 中：

```json
{
  "action_registry": {
    "move_forward": {
      "description": "控制机器人前进",
      "triggers": ["前进", "往前走", "向前", "go forward"],
      "event_class": "core.pub.event.hardware.ChassisMoveEvent",
      "params": {
        "linear_speed": {"type": "float", "default": 0.3, "range": [0.0, 1.0]},
        "duration": {"type": "float", "default": null, "range": [0.1, 30.0]}
      },
      "platform": ["car", "dog"],
      "category": "motion",
      "confirm_required": false
    },
    "dog_sit": {
      "description": "让小狗坐下",
      "triggers": ["坐下", "sit"],
      "event_class": "sub.controller.events.DogActionEvent",
      "params": {
        "action": {"type": "string", "const": "sit"}
      },
      "platform": ["dog"],
      "category": "action",
      "confirm_required": false
    }
  }
}
```

---

## 6. 关键词匹配引擎

`src/sub/llm_agent/keyword_matcher.py` 的匹配策略：

```python
class KeywordMatcher:
    def match(self, text: str) -> Optional[MatchResult]:
        # 1. 精确匹配: "停" → stop (优先级最高)
        # 2. 正则匹配: r"速度.*?(\d+)" → set_speed(speed=N)
        # 3. 同义词匹配: "别动" = "停止" → stop
        # 4. 模糊匹配: 编辑距离 < 2 → 候选列表
        # 5. 无匹配 → 返回 None, 交给 Ollama/在线 LLM
```

---

## 7. 反馈机制

每个指令执行后返回统一格式的反馈：

```json
{
  "command_id": "uuid",
  "status": "success|failed|timeout|rejected",
  "message": "已开始前进",
  "device_id": "car-001",
  "timestamp": 1700000000.0,
  "data": {}
}
```

反馈通过以下通道返回：
- **本地语音**: TTS 播报反馈消息
- **前端对话**: WebSocket 推送到聊天窗口
- **MQTT**: 发布到 `ac_fs32/{device_id}/events` topic
