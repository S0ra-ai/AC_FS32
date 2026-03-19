'''
:brief LiDAR 扫描数据处理工具
:desc
    提供扫描数据的过滤、分段、最近点查找和安全方向搜索等功能。
    所有方法均为静态方法，无状态依赖。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

import math
from typing import Dict, List, Optional

from core.hal.base import ScanPoint
from sub.logger import Logger

logger = Logger.get_logger("ScanProcessor")


class ScanProcessor:
    '''
    :brief LiDAR 扫描数据处理器
    :desc 提供扫描点集的过滤、分段和分析工具方法
    '''

    @staticmethod
    def filter_by_angle(
        scan: List[ScanPoint],
        min_angle: float,
        max_angle: float,
    ) -> List[ScanPoint]:
        '''
        :brief 按角度范围过滤扫描点
        :param scan: 扫描点列表
        :param min_angle: 最小角度 (度)
        :param max_angle: 最大角度 (度)
        :return: 过滤后的扫描点列表
        '''
        return [
            p for p in scan
            if min_angle <= p.angle_deg <= max_angle and p.distance_m > 0.01
        ]

    @staticmethod
    def filter_valid(scan: List[ScanPoint], min_distance: float = 0.01) -> List[ScanPoint]:
        '''
        :brief 过滤无效点（距离过小或质量为零）
        :param scan: 扫描点列表
        :param min_distance: 最小有效距离 (m)
        :return: 有效扫描点列表
        '''
        return [p for p in scan if p.distance_m > min_distance and p.quality > 0]

    @staticmethod
    def find_nearest(scan: List[ScanPoint]) -> Optional[ScanPoint]:
        '''
        :brief 查找最近的有效扫描点
        :param scan: 扫描点列表
        :return: 最近的 ScanPoint，无有效点返回 None
        '''
        valid = [p for p in scan if p.distance_m > 0.01]
        if not valid:
            return None
        return min(valid, key=lambda p: p.distance_m)

    @staticmethod
    def segment_scan(
        scan: List[ScanPoint],
        segment_size: float = 30.0,
    ) -> Dict[float, List[ScanPoint]]:
        '''
        :brief 将扫描数据按角度分段
        :param scan: 扫描点列表
        :param segment_size: 每段角度大小 (度)
        :return: {段中心角度: [该段内的扫描点]}
        '''
        segments: Dict[float, List[ScanPoint]] = {}
        for p in scan:
            if p.distance_m <= 0.01:
                continue
            seg_idx = int(p.angle_deg / segment_size)
            seg_center = (seg_idx + 0.5) * segment_size
            if seg_center not in segments:
                segments[seg_center] = []
            segments[seg_center].append(p)
        return segments

    @staticmethod
    def find_clear_direction(
        scan: List[ScanPoint],
        threshold: float,
        segment_size: float = 30.0,
    ) -> float:
        '''
        :brief 寻找最安全（最远离障碍物）的方向
        :param scan: 扫描点列表
        :param threshold: 障碍物判定阈值 (m)
        :param segment_size: 分段角度大小 (度)
        :return: 最佳方向角度 (度)，默认返回 180.0（正后方）
        '''
        segments = ScanProcessor.segment_scan(scan, segment_size)
        if not segments:
            return 180.0

        best_angle = 180.0
        best_min_dist = 0.0

        for center_angle, points in segments.items():
            if not points:
                continue
            min_dist = min(p.distance_m for p in points)
            if min_dist > best_min_dist:
                best_min_dist = min_dist
                best_angle = center_angle

        return best_angle

    @staticmethod
    def get_sector_min_distance(
        scan: List[ScanPoint],
        center_angle: float,
        half_width: float,
    ) -> float:
        '''
        :brief 获取指定扇区内的最小距离
        :param scan: 扫描点列表
        :param center_angle: 扇区中心角度 (度)
        :param half_width: 扇区半宽 (度)
        :return: 最小距离 (m)，无有效点返回 inf
        '''
        sector = ScanProcessor.filter_by_angle(
            scan,
            center_angle - half_width,
            center_angle + half_width,
        )
        if not sector:
            return float('inf')
        return min(p.distance_m for p in sector)
