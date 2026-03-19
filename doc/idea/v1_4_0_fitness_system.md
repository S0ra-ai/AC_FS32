# v1.4.0 健身互动系统

> **版本**: v1.4.0  
> **日期**: 2026/03/19  
> **状态**: 开发中

## 概述

为小狗平台新增面向青少年的仰卧起坐计数功能，并构建可扩展的运动识别框架。

## 核心特性

### 1. 仰卧起坐计数子模块 (situp_counter)
- 基于 MoveNet Lightning TFLite 姿态检测（aarch64 兼容）
- 肩-髋坐标差 + cos角度阈值 + 3帧去抖状态机
- 自动检测人体朝向（左/右）
- 60秒倒计时 + 鼓励语音播报

### 2. 预设命令扩展
- start_situp: 开始仰卧起坐（触发词: 仰卧起坐, 做仰卧起坐 等）
- stop_exercise: 停止运动
- query_exercise: 查询运动记录
- 通过 LLM Agent 3级语义理解系统分发

### 3. 后端健身数据模块
- ExerciseSession 数据库表
- REST API: GET /api/fitness/sessions|stats|leaderboard
- MQTT 数据接收: ac_fs32/+/fitness
- 对话系统集成（自然语言查询运动记录）

### 4. 前端健身面板
- FitnessView 页面：历史记录、统计卡片、排行榜
- FitnessDashboard 组件：今日概览、快速开始
- QuickCommands 健身分类

### 5. 运动引擎抽象基类
- ExerciseEngine ABC 预留接口
- 未来扩展: 俯卧撑、深蹲、平板支撑

## 语音交互流程

```
用户: "小狗，做仰卧起坐"
→ WakeupDetectedEvent
→ VoiceRecognitionResultEvent("做仰卧起坐")
→ LLMAgent keyword match → "start_situp"
→ ActionDispatcher → SitupStartEvent
→ SitupCounter:
   1. TTS "收到，请在摄像头前躺好"
   2. MoveNet 检测人体（4帧初始化）
   3. TTS "检测到你了，开始计数"
   4. 60s 倒计时 + 状态机计数
   5. 每10个 TTS 鼓励
   6. TTS "时间到，你做了N个"
   7. SitupSessionEndEvent → MQTT 上报
```

## 技术选型

| 组件 | 技术 | 原因 |
|------|------|------|
| 姿态检测 | MoveNet Lightning TFLite | aarch64兼容，轻量高效 |
| 计数算法 | cos角度阈值状态机 | 从bak/puppyfit_ws验证有效 |
| 语音交互 | 现有 interaction_manager | 复用已有架构 |
| 数据存储 | SQLAlchemy + SQLite | 与现有后端一致 |

## 新增文件清单

| 文件 | 说明 |
|------|------|
| src/sub/situp_counter/__init__.py | 子模块主类 |
| src/sub/situp_counter/events.py | 事件定义 |
| src/sub/situp_counter/states.py | 状态键定义 |
| src/sub/situp_counter/counter_engine.py | 计数引擎 |
| src/sub/situp_counter/exercise_base.py | 运动引擎基类 |
| config/situp_counter.json | 模块配置 |
| backend/fitness/ | 后端健身模块 |
| frontend/src/views/FitnessView.vue | 健身页面 |
| frontend/src/components/FitnessDashboard.vue | 健身仪表板 |
