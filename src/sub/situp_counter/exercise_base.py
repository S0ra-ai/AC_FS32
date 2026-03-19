'''
:brief 运动识别引擎抽象基类
:desc 提供统一的运动检测接口，子类实现具体运动的计数/计时逻辑。
     当前实现: SitupCounterEngine
     预留: PushupEngine, SquatEngine, PlankEngine

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Optional


class ExerciseEngine(ABC):
    '''
    :brief 运动识别引擎抽象基类
    :desc 定义运动检测的统一接口
    '''

    def __init__(self):
        self._count: int = 0
        self._state: str = "idle"
        self._initialized: bool = False

    @abstractmethod
    def reset(self) -> None:
        '''重置引擎状态'''
        pass

    @abstractmethod
    def process_init(self, keypoints) -> bool:
        '''
        :brief 初始化阶段处理
        :param keypoints: 关键点数据 shape [17, 3]
        :return: True 如果初始化完成
        '''
        pass

    @abstractmethod
    def process_frame(self, keypoints) -> bool:
        '''
        :brief 处理单帧
        :param keypoints: 关键点数据 shape [17, 3]
        :return: True 如果计数发生变化
        '''
        pass

    @property
    def count(self) -> int:
        return self._count

    @property
    def state(self) -> str:
        return self._state

    @property
    def initialized(self) -> bool:
        return self._initialized

    @property
    @abstractmethod
    def exercise_type(self) -> str:
        '''返回运动类型标识符'''
        pass

    @property
    def direction(self) -> str:
        '''返回检测方向（部分运动需要）'''
        return "unknown"
