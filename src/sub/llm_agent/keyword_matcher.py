'''
:brief 关键词匹配引擎
:desc 混合语义理解的第一级：零开销关键词/正则匹配。
      从 config/llm_agent.json 的 action_registry 加载动作定义，
      根据触发词进行精确匹配、正则匹配、同义词匹配。
      覆盖 90% 日常指令，无需 LLM 调用。

:author
:date 2026/03/19
:version 1.1.0
:history
    1.1.0 - 2026/03/19
        :brief 新增建图/导航/巡逻/外设/系统指令触发词
    1.0.0 - 2026/03/19
        :brief 初始版本，精确/正则/同义词/模糊匹配
'''
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from sub.logger import Logger

logger = Logger.get_logger("LLMAgent.KeywordMatcher")


@dataclass
class MatchResult:
    '''
    :brief 关键词匹配结果
    '''
    action_id: str = ""
    confidence: float = 0.0
    params: Dict[str, Any] = field(default_factory=dict)
    match_type: str = ""


# 内置触发词映射（中文语音指令 → action_id）
_DEFAULT_TRIGGERS: Dict[str, List[str]] = {
    "forward": ["前进", "往前走", "向前", "往前", "走"],
    "backward": ["后退", "往后退", "后退", "往后"],
    "turn_left": ["左转", "往左转", "向左转", "向左"],
    "turn_right": ["右转", "往右转", "向右转", "向右"],
    "stop": ["停", "停止", "别动", "刹车", "停下", "停下来"],
    "follow_person": ["跟着我", "跟随我", "跟随", "跟着"],
    "stop_follow": ["别跟了", "停止跟随", "不要跟了"],
    "object_tracking": ["追踪", "跟踪颜色", "追踪颜色"],
    "stop_tracking": ["停止追踪", "停止跟踪", "别追了"],
    "line_following": ["巡线", "沿线走", "循线"],
    "puppy_sit": ["坐下", "坐"],
    "puppy_stand": ["站起来", "起立", "站立", "站好"],
    "puppy_wave": ["招手", "挥手", "打招呼"],
    "puppy_bow": ["鞠躬"],
    "puppy_push_up": ["俯卧撑", "做俯卧撑"],
    "puppy_action": ["做个动作", "表演"],
    "puppy_set_gait": ["快走", "慢走", "切换步态"],
    "calibrate_imu": ["校准陀螺仪", "校准IMU", "校准imu"],
    "calibrate_camera": ["校准摄像头", "校准相机"],
    "calibrate_lidar": ["校准雷达", "校准激光雷达"],
    "calibration_status": ["校准状态", "查看校准"],
    "set_lidar_avoid": ["开启避障", "打开避障", "避障模式"],
    "set_lidar_follow": ["雷达跟随", "激光跟随"],
    "set_lidar_guard": ["守卫模式", "看守模式"],
    "set_lidar_off": ["关闭雷达", "关闭避障"],
    "set_wakeup_word": ["设置唤醒词"],
    "add_wakeup_word": ["添加唤醒词"],
    "remove_wakeup_word": ["移除唤醒词", "删除唤醒词"],
    "rgb_control": ["开灯", "关灯", "红灯", "绿灯", "蓝灯"],
    "start_mapping": ["开始建图", "建地图", "开始建模", "建图"],
    "stop_mapping": ["停止建图", "结束建图"],
    "save_map": ["保存地图"],
    "navigate_to": ["导航到", "去坐标", "前往"],
    "go_home": ["回原点", "回家", "回起点", "回到起点"],
    "start_patrol": ["开始巡逻", "巡逻", "自动巡逻"],
    "stop_patrol": ["停止巡逻", "结束巡逻"],
    "buzzer": ["响一下", "蜂鸣器", "嘟一下", "报警"],
    "led_on": ["打开LED", "开LED灯", "亮灯"],
    "led_off": ["关闭LED", "关LED灯", "灭灯"],
    "display_text": ["显示文字", "屏幕显示", "OLED显示"],
    "restart_module": ["重启模块", "重启子模块"],
    "shutdown": ["关机", "关闭系统", "系统关机", "关闭"],
    "start_situp": ["仰卧起坐", "做仰卧起坐", "开始仰卧起坐", "仰卧", "做运动"],
    "stop_exercise": ["停止运动", "结束运动", "停止计数", "不做了"],
    "query_exercise": ["运动记录", "健身数据", "做了多少个", "运动成绩", "健身记录", "查看成绩"],
}

# 正则模式匹配（带参数提取）
_REGEX_PATTERNS: List[Tuple[re.Pattern, str, Dict[str, str]]] = [
    # "速度设为0.5" / "速度0.3"
    (re.compile(r"速度.*?(\d+\.?\d*)"), "forward", {"linear_speed": "float"}),
    # "前进3秒" / "走3秒"
    (re.compile(r"(?:前进|走|向前).*?(\d+\.?\d*)\s*秒"), "forward", {"duration": "float"}),
    # "后退2秒"
    (re.compile(r"后退.*?(\d+\.?\d*)\s*秒"), "backward", {"duration": "float"}),
    # "左转90度" / "左转90"
    (re.compile(r"左转.*?(\d+\.?\d*)"), "turn_left", {"angular_speed": "float"}),
    # "右转90度"
    (re.compile(r"右转.*?(\d+\.?\d*)"), "turn_right", {"angular_speed": "float"}),
    # "追踪红色" / "跟踪蓝色"
    (re.compile(r"(?:追踪|跟踪)(.+?)(?:色|的|$)"), "object_tracking", {"target_value": "str"}),
    # "巡线黑色" / "沿黑线走"
    (re.compile(r"(?:巡|沿|循)(.+?)线"), "line_following", {"target_value": "str"}),
    # "步态切换为快走" / "步态fast"
    (re.compile(r"步态.*?(?:切换|设置|改).*?(\w+)"), "puppy_set_gait", {"gait_name": "str"}),
    # "设置唤醒词为小猫"
    (re.compile(r"(?:设置|修改)唤醒词.*?[为是](.+)"), "set_wakeup_word", {"word": "str"}),
    # "添加唤醒词小猫"
    (re.compile(r"添加唤醒词(.+)"), "add_wakeup_word", {"word": "str"}),
    # "删除唤醒词小狗"
    (re.compile(r"(?:移除|删除)唤醒词(.+)"), "remove_wakeup_word", {"word": "str"}),
    # RGB: "灯光变红色" / "灯变蓝"
    (re.compile(r"灯.*?(?:变|设|改).*?红"), "rgb_control", {"_rgb": "(255,0,0)"}),
    (re.compile(r"灯.*?(?:变|设|改).*?绿"), "rgb_control", {"_rgb": "(0,255,0)"}),
    (re.compile(r"灯.*?(?:变|设|改).*?蓝"), "rgb_control", {"_rgb": "(0,0,255)"}),
    (re.compile(r"灯.*?(?:变|设|改).*?白"), "rgb_control", {"_rgb": "(255,255,255)"}),
    # "导航到1.5, 2.0" / "去坐标1,2"
    (re.compile(r"(?:导航到|去坐标|前往).*?(\d+\.?\d*)\s*[,，]\s*(\d+\.?\d*)"), "navigate_to", {"x": "float", "y": "float"}),
    # "显示文字Hello" / "屏幕显示你好"
    (re.compile(r"(?:显示文字|屏幕显示|OLED显示)\s*(.+)"), "display_text", {"text": "str"}),
    # "重启语音模块" / "重启模块voice_recognition"
    (re.compile(r"重启.*?模块\s*(.+)"), "restart_module", {"module_name": "str"}),
    # "蜂鸣器响2秒"
    (re.compile(r"(?:蜂鸣器|响).*?(\d+\.?\d*)\s*秒"), "buzzer", {"duration": "float"}),
]

# 颜色名映射
_COLOR_MAP: Dict[str, str] = {
    "红": "red", "红色": "red",
    "蓝": "blue", "蓝色": "blue",
    "绿": "green", "绿色": "green",
    "黄": "yellow", "黄色": "yellow",
    "白": "white", "白色": "white",
    "黑": "black", "黑色": "black",
    "橙": "orange", "橙色": "orange",
}


class KeywordMatcher:
    '''
    :brief 关键词匹配引擎
    :desc 三级匹配策略：精确 → 正则 → 模糊
    '''

    def __init__(self, action_registry: Optional[Dict] = None):
        '''
        :brief 初始化匹配引擎
        :param action_registry: action_registry 配置（可选，用于补充触发词）
        '''
        self._triggers: Dict[str, List[str]] = dict(_DEFAULT_TRIGGERS)
        self._reverse_map: Dict[str, str] = {}

        # 从 action_registry 合并额外触发词（examples 字段）
        if action_registry:
            self._merge_registry_triggers(action_registry)

        # 构建反向索引（触发词 → action_id）
        self._build_reverse_map()

    def match(self, text: str) -> Optional[MatchResult]:
        '''
        :brief 匹配用户输入文本
        :desc 匹配策略优先级：精确匹配 > 正则匹配 > 模糊匹配
        :param text: 用户输入的原始文本
        :return: MatchResult 或 None（无匹配）
        '''
        text = text.strip()
        if not text:
            return None

        # Level 1: 精确匹配
        result = self._exact_match(text)
        if result:
            return result

        # Level 2: 正则匹配（带参数提取）
        result = self._regex_match(text)
        if result:
            return result

        # Level 3: 包含匹配（关键词出现在句子中）
        result = self._contains_match(text)
        if result:
            return result

        return None

    def _exact_match(self, text: str) -> Optional[MatchResult]:
        '''
        :brief 精确匹配触发词
        '''
        action_id = self._reverse_map.get(text)
        if action_id:
            return MatchResult(
                action_id=action_id,
                confidence=1.0,
                match_type="exact",
            )

        # 特殊处理：RGB 颜色词
        if text in ("开灯",):
            return MatchResult(
                action_id="rgb_control",
                confidence=1.0,
                params={"colors": [(0, 255, 255, 255)]},
                match_type="exact",
            )
        if text in ("关灯",):
            return MatchResult(
                action_id="rgb_control",
                confidence=1.0,
                params={"colors": [(0, 0, 0, 0)]},
                match_type="exact",
            )
        color_triggers = {"红灯": "red", "绿灯": "green", "蓝灯": "blue"}
        if text in color_triggers:
            color = color_triggers[text]
            rgb = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255)}[color]
            return MatchResult(
                action_id="rgb_control",
                confidence=1.0,
                params={"colors": [(0, *rgb)]},
                match_type="exact",
            )

        return None

    def _regex_match(self, text: str) -> Optional[MatchResult]:
        '''
        :brief 正则匹配（支持参数提取）
        '''
        for pattern, action_id, param_spec in _REGEX_PATTERNS:
            m = pattern.search(text)
            if m:
                params: Dict[str, Any] = {}
                groups = m.groups()

                for i, (param_name, param_type) in enumerate(param_spec.items()):
                    if param_name.startswith("_"):
                        # 特殊参数（如 _rgb），直接使用值
                        if param_name == "_rgb":
                            rgb_str = param_type
                            rgb_match = re.match(r"\((\d+),(\d+),(\d+)\)", rgb_str)
                            if rgb_match:
                                r, g, b = int(rgb_match.group(1)), int(rgb_match.group(2)), int(rgb_match.group(3))
                                params["colors"] = [(0, r, g, b)]
                        continue

                    if i < len(groups) and groups[i]:
                        raw_value = groups[i].strip()
                        if param_type == "float":
                            try:
                                params[param_name] = float(raw_value)
                            except ValueError:
                                pass
                        elif param_type == "int":
                            try:
                                params[param_name] = int(raw_value)
                            except ValueError:
                                pass
                        elif param_type == "str":
                            # 颜色名翻译
                            params[param_name] = _COLOR_MAP.get(raw_value, raw_value)

                return MatchResult(
                    action_id=action_id,
                    confidence=0.9,
                    params=params,
                    match_type="regex",
                )

        return None

    def _contains_match(self, text: str) -> Optional[MatchResult]:
        '''
        :brief 包含匹配（触发词出现在句子中）
        :desc 按触发词长度降序匹配，避免短词误匹配
        '''
        # 按触发词长度降序排列（优先匹配更长的词）
        sorted_triggers = sorted(
            self._reverse_map.items(),
            key=lambda x: len(x[0]),
            reverse=True,
        )

        for trigger, action_id in sorted_triggers:
            if len(trigger) < 2:
                continue
            if trigger in text:
                return MatchResult(
                    action_id=action_id,
                    confidence=0.7,
                    match_type="contains",
                )

        return None

    def _merge_registry_triggers(self, registry: Dict) -> None:
        '''
        :brief 从 action_registry 合并触发词
        '''
        for action_id, action_def in registry.items():
            examples = action_def.get("examples", [])
            if not examples:
                continue

            # 提取中文触发词
            chinese_triggers = [
                ex for ex in examples
                if any('\u4e00' <= c <= '\u9fff' for c in str(ex))
            ]
            if chinese_triggers and action_id not in self._triggers:
                self._triggers[action_id] = chinese_triggers

    def _build_reverse_map(self) -> None:
        '''
        :brief 构建触发词到 action_id 的反向索引
        '''
        self._reverse_map.clear()
        for action_id, triggers in self._triggers.items():
            for trigger in triggers:
                trigger = trigger.strip()
                if trigger:
                    self._reverse_map[trigger] = action_id


__all__ = ["KeywordMatcher", "MatchResult"]
