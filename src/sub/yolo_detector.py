"""
:brief YOLOv8 目标检测子模块
:desc
    基于 YOLOv8 的通用目标检测模块。订阅视频流通道，按可配置频率
    执行推理，将检测结果通过 DetectionResultEvent 发布到事件总线。
    支持 CPU 和 CUDA 设备，模型通过 ModelManager 管理。

:author AI
:date 2026/03/18
:version 2.0.0
:history
    2.0.0 - 2026/03/22
        :brief YOLOv5 → YOLOv8 迁移 (issue #19)
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, List, TYPE_CHECKING

from core.EventBus import Event
from core.init.submod import SubModule
from core.pub.event.vision import DetectionResultEvent
from core.pub.states.vision import (
    KEY_VISION_YOLO_ACTIVE,
    KEY_VISION_YOLO_MODEL_LOADED,
)
from sub.logger import Logger

if TYPE_CHECKING:
    import numpy as np

logger = Logger.get_logger("YoloDetector")

# 可选依赖
try:
    import torch
except ImportError:
    torch = None
    logger.debug("[YoloDetector] torch 未安装")

try:
    import cv2
except ImportError:
    cv2 = None
    logger.debug("[YoloDetector] cv2 未安装")


# ================================================================
# Events
# ================================================================


@dataclass
class YoloStartEvent(Event):
    """YOLO 检测启动事件"""

    pass


@dataclass
class YoloStopEvent(Event):
    """YOLO 检测停止事件"""

    pass


# ================================================================
# States
# ================================================================

"""
YOLO 最近一次检测目标数量
:type int
:values 非负整数
"""
KEY_YOLO_DETECTION_COUNT = "yolo_detector.detection_count"

"""
YOLO 推理耗时（毫秒）
:type float
:values 正浮点数
"""
KEY_YOLO_INFERENCE_TIME_MS = "yolo_detector.inference_time_ms"

"""
YOLO 已处理帧数
:type int
:values 非负整数
"""
KEY_YOLO_FRAME_COUNT = "yolo_detector.frame_count"


# ================================================================
# Main Class
# ================================================================


class YoloDetector(SubModule):
    """
    :brief YOLOv8 目标检测器
    :desc
        接收 YoloStartEvent 启动检测，订阅 video_stream 通道，
        按 throttle 间隔执行推理并发布 DetectionResultEvent。
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "yolo_detector"

        self._detecting: bool = False
        self._model = None
        self._model_loaded: bool = False
        self._device: str = "cpu"
        self._confidence_threshold: float = 0.5
        self._iou_threshold: float = 0.45
        self._input_size: int = 640
        self._max_detections: int = 20
        self._filter_classes: List[str] = []
        self._video_channel = None
        self._frame_count: int = 0
        self._last_inference_time: float = 0.0
        self._throttle_interval: float = 0.1  # 最短推理间隔（秒）

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化 YOLO 检测模块
        """
        try:
            config = self._load_config("yolo_detector", kwargs)

            model_cfg = config.get("model", {})
            inference_cfg = config.get("inference", {})

            self._device = model_cfg.get("device", "cpu")
            self._confidence_threshold = model_cfg.get("confidence_threshold", 0.5)
            self._iou_threshold = model_cfg.get("iou_threshold", 0.45)
            self._input_size = inference_cfg.get("input_size", 640)
            self._max_detections = inference_cfg.get("max_detections", 20)
            self._filter_classes = inference_cfg.get("classes", [])
            self._throttle_interval = config.get("throttle_interval", 0.1)

            # 通过 ModelManager 解析模型路径，回退到配置文件路径
            model_name = model_cfg.get("name", "yolov8s")
            model_path = self._resolve_model_path(model_cfg)
            auto_load = config.get("auto_start", False)

            if auto_load:
                self._load_model(model_name, model_path)

            # 视频流通道
            if self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")

            # 初始化状态
            self.stateStore.set(KEY_VISION_YOLO_ACTIVE, False)
            self.stateStore.set(KEY_VISION_YOLO_MODEL_LOADED, self._model_loaded)
            self.stateStore.set(KEY_YOLO_DETECTION_COUNT, 0)
            self.stateStore.set(KEY_YOLO_INFERENCE_TIME_MS, 0.0)
            self.stateStore.set(KEY_YOLO_FRAME_COUNT, 0)

            self.subscribe_events()

            self._initialized = True
            logger.info(f"[YoloDetector] 初始化完成 (device={self._device})")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E4002")

    def shutdown(self) -> None:
        self._stop_detecting()
        self._unload_model()
        self.unsubscribe_events()
        self._initialized = False
        logger.info("[YoloDetector] 已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 模型管理 ============

    def _resolve_model_path(self, model_cfg: Dict[str, Any]) -> str:
        """
        :brief 通过 ModelManager 解析模型路径，回退到配置文件路径
        :param model_cfg: 模型配置字典
        :return: 解析后的模型路径字符串
        """
        # 优先通过 ModelManager 获取模型路径
        try:
            from core.ModelManager import get_model_manager

            model_mgr = get_model_manager()
            if model_mgr.is_registered("model_yolo"):
                resolved = model_mgr.get_model_path("model_yolo")
                if resolved is not None and resolved.exists():
                    logger.info(f"[YoloDetector] 通过 ModelManager 解析模型路径: {resolved}")
                    return str(resolved)
                elif resolved is not None:
                    logger.debug(f"[YoloDetector] ModelManager 路径不存在: {resolved}")
        except Exception as e:
            logger.debug(f"[YoloDetector] ModelManager 不可用: {e}")

        # 回退到配置文件中的路径
        config_path = model_cfg.get("path", "")
        if config_path:
            logger.info(f"[YoloDetector] 使用配置文件模型路径: {config_path}")
        return config_path

    def _load_model(self, model_name: str, model_path: str) -> bool:
        """
        :brief 加载 YOLOv8 模型
        :param model_name: 模型名称 (如 "yolov8s")
        :param model_path: 模型文件路径
        :return: 是否加载成功
        """
        try:
            from ultralytics import YOLO
        except ImportError:
            logger.error("[YoloDetector] ultralytics 未安装，无法加载模型")
            return False

        try:
            if model_path:
                self._model = YOLO(model_path)
            else:
                self._model = YOLO(f"{model_name}.pt")

            self._model_loaded = True
            self.stateStore.set(KEY_VISION_YOLO_MODEL_LOADED, True)
            logger.info(f"[YoloDetector] 模型 {model_name} 加载成功 (device={self._device})")
            return True

        except Exception as e:
            logger.error(f"[YoloDetector] 模型加载失败: {e}")
            self._model_loaded = False
            self.stateStore.set(KEY_VISION_YOLO_MODEL_LOADED, False)
            return False

    def _unload_model(self) -> None:
        """
        :brief 卸载模型，释放显存/内存
        """
        if self._model is not None:
            del self._model
            self._model = None
            self._model_loaded = False
            self.stateStore.set(KEY_VISION_YOLO_MODEL_LOADED, False)

            if torch is not None and torch.cuda.is_available():
                torch.cuda.empty_cache()

            logger.info("[YoloDetector] 模型已卸载")

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(YoloStartEvent, self._on_start)
        self.eventBus.subscribe(YoloStopEvent, self._on_stop)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(YoloStartEvent, self._on_start)
        self.eventBus.unsubscribe(YoloStopEvent, self._on_stop)

    # ============ 事件处理 ============

    def _on_start(self, event: YoloStartEvent) -> None:
        """
        :brief 启动检测
        """
        if not self._model_loaded:
            model_cfg = self._current_config.get("model", {})
            model_path = self._resolve_model_path(model_cfg)
            if not self._load_model(
                model_cfg.get("name", "yolov8s"),
                model_path,
            ):
                logger.error("[YoloDetector] 模型未加载，无法启动检测")
                return

        if self._video_channel and not self._detecting:
            self._video_channel.subscribe(self._process_frame)

        self._detecting = True
        self._frame_count = 0
        self.stateStore.set(KEY_VISION_YOLO_ACTIVE, True)
        logger.info("[YoloDetector] 检测已启动")

    def _on_stop(self, event: YoloStopEvent) -> None:
        self._stop_detecting()

    def _stop_detecting(self) -> None:
        if self._detecting and self._video_channel:
            self._video_channel.unsubscribe(self._process_frame)

        self._detecting = False
        self.stateStore.set(KEY_VISION_YOLO_ACTIVE, False)
        logger.info("[YoloDetector] 检测已停止")

    # ============ 帧处理 ============

    def _process_frame(self, frame: "np.ndarray") -> None:
        """
        :brief 处理视频帧，执行 YOLO 推理
        :param frame: BGR 格式图像帧
        """
        if not self._detecting or self._model is None or cv2 is None:
            return

        # 频率节流
        now = time.monotonic()
        if now - self._last_inference_time < self._throttle_interval:
            return
        self._last_inference_time = now

        try:
            h, w = frame.shape[:2]
            self._frame_count += 1

            # 推理 (YOLOv8 API)
            t_start = time.monotonic()
            results = self._model.predict(
                frame,
                imgsz=self._input_size,
                conf=self._confidence_threshold,
                iou=self._iou_threshold,
                max_det=self._max_detections,
                classes=self._filter_classes or None,
                device=self._device,
                verbose=False,
            )
            t_end = time.monotonic()
            inference_ms = (t_end - t_start) * 1000

            # 解析结果 (YOLOv8 boxes format)
            detections = []
            if results and len(results) > 0 and results[0].boxes is not None:
                boxes = results[0].boxes
                for i in range(len(boxes)):
                    x1, y1, x2, y2 = boxes.xyxy[i].tolist()
                    conf = boxes.conf[i].item()
                    cls_id = int(boxes.cls[i].item())
                    cls_name = results[0].names[cls_id]

                    detections.append(
                        {
                            "class_name": cls_name,
                            "class_id": int(cls_id),
                            "confidence": round(conf, 4),
                            "bbox": {
                                "x": round(x1 / w, 4),
                                "y": round(y1 / h, 4),
                                "w": round((x2 - x1) / w, 4),
                                "h": round((y2 - y1) / h, 4),
                            },
                        }
                    )

            # 更新状态
            self.stateStore.set(KEY_YOLO_DETECTION_COUNT, len(detections))
            self.stateStore.set(KEY_YOLO_INFERENCE_TIME_MS, round(inference_ms, 2))
            self.stateStore.set(KEY_YOLO_FRAME_COUNT, self._frame_count)

            # 发布检测结果
            self.eventBus.publish(
                DetectionResultEvent(
                    source=self.module_name,
                    detections=detections,
                    frame_id=self._frame_count,
                )
            )

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
