'''
:brief 系统核心状态键定义
:desc 定义系统级别的运行状态，包括初始化状态、运行状态、平台类型和各硬件流启用状态

:author k1d
:date 2026/01/04
:version 1.1.0
:history
    1.1.0 - 2026/03/15
        :brief 添加平台类型常量和状态键
    1.0.0 - 2026/01/04
        :brief 初始版本
'''
from typing import Literal


# ============ 平台类型常量 ============

'''
平台类型: 测试平台 (Windows 开发环境)
:type int
:value 0
'''
PLATFORM_TEST = 0

'''
平台类型: 小车 (Ackermann 底盘)
:type int
:value 1
'''
PLATFORM_CAR = 1

'''
平台类型: 小狗 (四足机器人)
:type int
:value 2
'''
PLATFORM_DOG = 2

'''
平台类型名称映射
'''
PLATFORM_NAMES = {
    PLATFORM_TEST: "测试平台",
    PLATFORM_CAR: "小车",
    PLATFORM_DOG: "小狗",
}

PLATFORM_KEY_TO_CONST = {
    "test": PLATFORM_TEST,
    "car": PLATFORM_CAR,
    "dog": PLATFORM_DOG,
}

PLATFORM_CONST_TO_KEY = {
    PLATFORM_TEST: "test",
    PLATFORM_CAR: "car",
    PLATFORM_DOG: "dog",
}


# ============ 系统状态键 ============

'''
系统平台类型
:type int
:values 0 - 测试平台 | 1 - 小车 | 2 - 小狗
'''
KEY_SYSTEM_PLATFORM = "system.platform"

'''
物理平台类型
:type int
:values 0 - 测试平台 | 1 - 小车 | 2 - 小狗
'''
KEY_SYSTEM_PHYSICAL_PLATFORM = "system.physical_platform"

'''
当前生效的平台类型
:type int
:values 0 - 测试平台 | 1 - 小车 | 2 - 小狗
'''
KEY_SYSTEM_EFFECTIVE_PLATFORM = "system.effective_platform"

'''
系统初始化状态
:type bool
:values True - 系统已完成初始化 | False - 系统未初始化
'''
KEY_SYSTEM_INITIALIZED = "system.initialized"

'''
系统主循环运行状态
:type bool
:values True - 系统主循环正在运行 | False - 系统主循环已停止
'''
KEY_SYSTEM_RUNNING = "system.running"

'''
视频流启用状态
:type bool
:values True - 视频流已启用 | False - 视频流未启用
'''
KEY_SYSTEM_VIDEO_ENABLED = "system.video_enabled"

'''
音频输入流启用状态
:type bool
:values True - 音频输入流已启用 | False - 音频输入流未启用
'''
KEY_SYSTEM_AUDIO_IN_ENABLED = "system.audio_in_enabled"

'''
音频输出流启用状态
:type bool
:values True - 音频输出流已启用 | False - 音频输出流未启用
'''
KEY_SYSTEM_AUDIO_OUT_ENABLED = "system.audio_out_enabled"

'''
仿真模式是否激活
:type bool
:values True - 仿真模式，底盘不发电机指令 | False - 正常模式
'''
KEY_SYSTEM_SIMULATION_MODE = "system.simulation_mode"

'''
仿真平台类型
:type str
:values "car" | "dog" | "test"
'''
KEY_SYSTEM_SIMULATION_PLATFORM = "system.simulation_platform"


# 状态值类型定义
SystemBoolState = Literal[True, False]

