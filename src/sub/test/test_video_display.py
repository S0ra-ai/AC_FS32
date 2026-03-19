'''
:brief 视频流显示测试脚本
:description
    演示如何订阅 StreamChannel 并显示实时视频画面。
    此脚本模拟了一个外部模块，通过订阅 MainController 的视频流通道来获取并显示数据。

:author k1d
:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief First Commit
'''
import sys
import time
import cv2
import queue
import threading
from pathlib import Path

# 将 src 目录添加到 sys.path，以便导入 main 和 core
# 假设当前文件在 src/sub/test/ 下
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from sub.logger import Logger
from main import MainController
from core.pub.event import VideoStreamControlEvent

# 获取 logger 实例
logger = Logger.get_logger("TestVideoDisplay")

class VideoViewer:
    def __init__(self, channel):
        self.channel = channel
        # 用于在 Worker 线程和 UI 主线程之间传递帧
        self.frame_queue = queue.Queue(maxsize=2)
        self.running = True
        
        # 订阅视频流
        # 当 StreamChannel 收到新帧时，会调用 self.on_frame
        self.channel.subscribe(self.on_frame)
        logger.info("Subscribed to video channel.")
        
    def on_frame(self, frame):
        '''
        回调函数：由 StreamChannel 的 Worker 线程调用
        注意：不要在这里直接调用 cv2.imshow，因为 GUI 操作通常需要在主线程进行
        '''
        if not self.running:
            return
            
        # 将帧放入队列，由主线程显示
        try:
            # 如果队列满了，移除旧的（丢帧策略，保证显示最新）
            if self.frame_queue.full():
                self.frame_queue.get_nowait()
            self.frame_queue.put_nowait(frame)
        except:
            pass

    def run_display(self):
        '''
        主线程运行显示循环
        '''
        logger.info("Starting display loop. Press 'q' to exit.")
        while self.running:
            try:
                # 等待获取帧，超时 0.1秒，避免阻塞无法响应退出
                frame = self.frame_queue.get(timeout=0.1)
                
                cv2.imshow("StreamChannel Video Feed", frame)
                
                # 按 'q' 退出
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    logger.info("Quit signal received.")
                    self.running = False
                    break
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Display error: {e}")
                
        cv2.destroyAllWindows()

if __name__ == "__main__":
    logger.info(">>> Initializing MainController...")
    # 1. 初始化主控
    controller = MainController()
    controller.setup_hardware()
    controller.start()
    
    # 2. 初始化查看器并注入通道
    # 获取 video_stream 通道并传给 VideoViewer
    if "video_stream" in controller.channels:
        viewer = VideoViewer(controller.channels["video_stream"])
    else:
        logger.error("Error: 'video_stream' channel not found.")
        controller.stop()
        sys.exit(1)
    
    # 3. 发送开启视频流指令
    # 模拟业务逻辑：请求开启摄像头
    logger.info(">>> Requesting Video Start...")
    controller.event_bus.publish(VideoStreamControlEvent(action="start"))
    
    # 4. 在主线程运行显示循环
    try:
        viewer.run_display()
    except KeyboardInterrupt:
        logger.info("Interrupted by user.")
    finally:
        # 5. 清理资源
        logger.info(">>> Stopping system...")
        viewer.running = False
        controller.event_bus.publish(VideoStreamControlEvent(action="stop"))
        controller.stop()
        sys.exit(0)
