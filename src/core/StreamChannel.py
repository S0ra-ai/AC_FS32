'''
:brief 核心实时数据流模块
:description
    提供系统级的实时数据流传输通道。
    专用于承载高频、实时、允许丢帧的数据流（如视频流、音频流）。
    核心特性：实时性优先、背压控制、慢消费者隔离。

:author k1d
:date 2025/12/27
:version 0.1.0
:history
    0.1.0 - 2025/12/27
        :brief First Commit
'''
import logging
import threading
import queue
import time
from typing import Any, Callable, List

logger = logging.getLogger(__name__)

# 定义流数据回调类型
StreamCallback = Callable[[Any], None]

class StreamChannel:
    '''
    :brief 实时数据流通道。
    
    :desc 用于承载实时、连续、高频的数据流。
    
    :attention
        架构约束：
            1. 实时性优先于完整性（允许丢帧）。
            2. 慢消费者不能拖垮快生产者。
            3. 线程安全。
            4. 不可回溯。
    '''

    def __init__(self, name: str, maxsize: int = 10, drop_oldest: bool = True):
        '''
        :brief 初始化流通道
        
        :args
            name (str): 通道名称（用于日志和调试）
            maxsize (int): 内部缓冲区的最大容量
            drop_oldest (bool): 缓冲区满时的策略
                                True: 丢弃最旧的数据（推荐，保证获取最新）
                                False: 丢弃当前写入的数据（保持旧数据完整性）
        '''
        self.name = name
        self._maxsize = maxsize
        self._drop_oldest = drop_oldest
        
        # 订阅者列表
        self._subscribers: List[StreamCallback] = []
        self._sub_lock = threading.RLock()
        
        # 内部处理队列
        # 注意：这里使用 queue.Queue 作为缓冲区
        self._queue: queue.Queue = queue.Queue(maxsize=maxsize)
        
        # 消费者线程控制
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker_loop, name=f"StreamWorker-{name}", daemon=True)
        self._worker_thread.start()

    def publish(self, data: Any) -> None:
        '''
        :brief 发布数据到流通道
        
        :attention
            此方法是非阻塞的（或极短阻塞）
            如果缓冲区已满，将根据策略丢弃数据
        
        :args
            data (Any): 要发布的数据帧
        '''
        if not self._running:
            logger.warning(f"StreamChannel '{self.name}' is closed. Cannot publish.")
            return

        try:
            # 尝试非阻塞写入
            self._queue.put(data, block=False)
        except queue.Full:
            if self._drop_oldest:
                # 策略：丢弃最旧数据
                try:
                    # 尝试移除一个旧数据（可能被 worker 刚好取走，所以要 try）
                    _ = self._queue.get_nowait()
                    # 再次尝试写入（仍可能满，如果竞争激烈，这里选择放弃本次写入以保生产性能）
                    self._queue.put(data, block=False)
                    # logger.debug(f"StreamChannel '{self.name}': Dropped oldest frame to make room.")
                except (queue.Empty, queue.Full):
                    # 极端并发下的情况，忽略本次写入
                    pass
            else:
                # 策略：丢弃最新数据（即当前数据）
                # logger.debug(f"StreamChannel '{self.name}': Buffer full. Dropped new frame.")
                pass

    def subscribe(self, callback: StreamCallback) -> None:
        '''
        :brief 订阅数据流
        
        :args
            callback (StreamCallback): 数据接收回调函数
        '''
        with self._sub_lock:
            if callback not in self._subscribers:
                self._subscribers.append(callback)
                logger.debug(f"StreamChannel '{self.name}': Subscriber added.")

    def unsubscribe(self, callback: StreamCallback) -> None:
        '''
        :brief 取消订阅
        
        :args
            callback (StreamCallback): 已注册的回调函数
        '''
        with self._sub_lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)
                logger.debug(f"StreamChannel '{self.name}': Subscriber removed.")

    def get_stats(self) -> dict:
        '''
        :brief 获取通道统计信息
        :return 包含 name, subscriber_count, queue_size, max_size, running 的字典
        '''
        with self._sub_lock:
            subscriber_count = len(self._subscribers)
        return {
            'name': self.name,
            'subscribers': subscriber_count,
            'queue_size': self._queue.qsize(),
            'max_size': self._maxsize,
            'running': self._running
        }

    def close(self) -> None:
        '''
        :brief 关闭流通道，停止工作线程
        '''
        self._running = False
        # 放入一个哨兵对象以唤醒 worker 线程（如果它在等待）
        try:
            self._queue.put(None, block=False)
        except queue.Full:
            pass # 队列满也没关系，worker 会在下一次循环检查 _running
            
        if self._worker_thread.is_alive():
            self._worker_thread.join(timeout=1.0)
        logger.info(f"StreamChannel '{self.name}' closed.")

    def _worker_loop(self) -> None:
        '''
        :brief 内部工作线程循环
        :desc 负责从队列取出数据并分发给所有订阅者
        '''
        while self._running:
            try:
                # 阻塞等待数据，设置超时以便定期检查 _running 状态
                data = self._queue.get(timeout=0.5)
                
                if data is None: # 哨兵检查
                    continue
                
                # 获取当前订阅者快照
                with self._sub_lock:
                    callbacks = self._subscribers[:]
                
                # 分发数据
                for cb in callbacks:
                    try:
                        cb(data)
                    except Exception as e:
                        # 隔离订阅者异常，防止影响其他订阅者或 worker 线程
                        logger.exception(f"StreamChannel '{self.name}': Error in subscriber {cb.__name__}: {e}")
                        
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"StreamChannel '{self.name}': Worker error: {e}")

if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
    
    logger.info("--- System Booting ---")
    
    # 创建一个视频流通道，缓冲区很小，强制丢帧
    video_stream = StreamChannel(name="cam_front", maxsize=5, drop_oldest=True)
    
    # 1. 定义订阅者
    def fast_display(frame):
        '''快消费者：模拟实时显示'''
        # logger.info(f"[Display] Show frame {frame['id']}")
        pass

    def slow_recorder(frame):
        '''慢消费者：模拟耗时的录制/编码'''
        time.sleep(0.1) # 模拟 100ms 的处理耗时
        logger.info(f"[Recorder] Saved frame {frame['id']}")

    # 2. 订阅
    video_stream.subscribe(fast_display)
    video_stream.subscribe(slow_recorder)
    
    # 3. 生产者循环
    logger.info("\n--- Streaming Started (Producer: 30 FPS, Recorder: 10 FPS) ---")
    try:
        for i in range(20):
            frame = {"id": i, "data": "bytes...", "ts": time.time()}
            video_stream.publish(frame)
            logger.info(f"[Camera] Published frame {i}")
            
            # 模拟 30 FPS (约 33ms 一帧)
            time.sleep(0.033)
            
    except KeyboardInterrupt:
        pass
        
    # 等待一会儿让慢消费者处理完缓冲区里剩余的（部分）数据
    time.sleep(1.0)
    
    logger.info("\n--- Closing Stream ---")
    video_stream.close()
    logger.info("--- Done ---")
