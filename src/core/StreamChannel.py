'''
:brief 核心实时数据流模块
:description
    提供系统级的实时数据流传输通道。
    专用于承载高频、实时、允许丢帧的数据流（如视频流、音频流）。
    核心特性：实时性优先、背压控制、慢消费者隔离。

    架构：Per-Subscriber Queue 模型
    每个订阅者拥有独立的缓冲队列和工作线程，
    慢消费者不会拖垮快消费者，实现真正的并行分发。

:author k1d
:date 2025/12/27
:version 0.2.0
:history
    0.2.0 - 2026/03/20
        :brief 重写为 Per-Subscriber Queue 架构，支持订阅者独立缓冲和并行消费
    0.1.0 - 2025/12/27
        :brief First Commit
'''
import logging
import threading
import queue
import time
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

StreamCallback = Callable[[Any], None]


class _SubscriberSlot:
    '''
    :brief 单个订阅者的独立队列与工作线程
    :desc 每个订阅者拥有自己的缓冲队列和消费线程，实现订阅者间的完全隔离。
    '''

    def __init__(self, channel_name: str, callback: StreamCallback,
                 maxsize: int, drop_oldest: bool):
        '''
        :brief 初始化订阅者槽位
        :param channel_name: 所属通道名称（用于线程命名和日志）
        :param callback: 订阅者回调函数
        :param maxsize: 此订阅者的独立队列容量
        :param drop_oldest: 队列满时是否丢弃最旧数据
        '''
        self._channel_name = channel_name
        self._callback = callback
        self._maxsize = maxsize
        self._drop_oldest = drop_oldest
        self._queue: queue.Queue = queue.Queue(maxsize=maxsize)
        self._running = False
        self._thread: Optional[threading.Thread] = None

    @property
    def callback_name(self) -> str:
        return getattr(self._callback, '__name__', repr(self._callback))

    def put(self, data: Any) -> None:
        '''
        :brief 非阻塞地将数据放入此订阅者的队列
        :param data: 数据帧
        '''
        try:
            self._queue.put(data, block=False)
        except queue.Full:
            if self._drop_oldest:
                try:
                    self._queue.get_nowait()
                    self._queue.put(data, block=False)
                except (queue.Empty, queue.Full):
                    pass
            # drop_oldest=False 时直接丢弃当前数据

    def start(self) -> None:
        '''
        :brief 启动此订阅者的工作线程
        '''
        if self._running:
            return
        self._running = True
        thread_name = f"StreamSub-{self._channel_name}-{self.callback_name}"
        self._thread = threading.Thread(target=self._worker, name=thread_name, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        '''
        :brief 停止工作线程并等待退出
        '''
        self._running = False
        # 清空队列，确保 sentinel 能放入
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        try:
            self._queue.put(None, block=False)
        except queue.Full:
            logger.warning(
                f"StreamChannel '{self._channel_name}': "
                f"Failed to put sentinel for subscriber '{self.callback_name}'"
            )
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
            if self._thread.is_alive():
                logger.warning(
                    f"StreamChannel '{self._channel_name}': "
                    f"Worker thread for subscriber '{self.callback_name}' did not stop in time"
                )

    def _worker(self) -> None:
        '''
        :brief 工作线程：从队列取数据并调用回调
        '''
        while self._running:
            try:
                data = self._queue.get(timeout=0.5)
                # 优先检测 sentinel，确保异常不会阻碍退出
                if data is None:
                    break
                try:
                    self._callback(data)
                except Exception as e:
                    logger.exception(
                        f"StreamChannel '{self._channel_name}': "
                        f"Error in subscriber '{self.callback_name}': {e}"
                    )
            except queue.Empty:
                continue

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()

    @property
    def max_size(self) -> int:
        return self._maxsize


class StreamChannel:
    '''
    :brief 实时数据流通道（Per-Subscriber Queue 架构）

    :desc 每个订阅者拥有独立的缓冲队列和工作线程，
          publish() 将数据分发到各订阅者队列，慢消费者不会阻塞快消费者。

    :attention
        架构约束：
            1. 实时性优先于完整性（允许丢帧）。
            2. 慢消费者不能拖垮快生产者或其他消费者。
            3. 线程安全。
            4. 不可回溯。
    '''

    def __init__(self, name: str, maxsize: int = 10, drop_oldest: bool = True,
                 on_subscriber_change: Optional[Callable[[str, int], None]] = None):
        '''
        :brief 初始化流通道
        :param name: 通道名称（用于日志和调试）
        :param maxsize: 每个订阅者队列的默认最大容量
        :param drop_oldest: 队列满时的默认策略（True=丢弃最旧，False=丢弃最新）
        :param on_subscriber_change: 订阅者数量变化回调 (channel_name, count) -> None
        '''
        self.name = name
        self._maxsize = maxsize
        self._drop_oldest = drop_oldest
        self._on_subscriber_change = on_subscriber_change

        self._subscribers: Dict[StreamCallback, _SubscriberSlot] = {}
        self._sub_lock = threading.RLock()
        self._running = True

    def publish(self, data: Any) -> None:
        '''
        :brief 发布数据到所有订阅者的独立队列
        :param data: 要发布的数据帧
        '''
        if not self._running:
            return

        with self._sub_lock:
            slots = list(self._subscribers.values())

        for slot in slots:
            slot.put(data)

    def subscribe(self, callback: StreamCallback, maxsize: int = None) -> None:
        '''
        :brief 订阅数据流，为此订阅者创建独立队列和工作线程
        :param callback: 数据接收回调函数
        :param maxsize: 此订阅者的队列容量（None 则使用通道默认值）
        '''
        sub_count = None
        with self._sub_lock:
            if callback in self._subscribers:
                return
            slot_maxsize = maxsize if maxsize is not None else self._maxsize
            slot = _SubscriberSlot(self.name, callback, slot_maxsize, self._drop_oldest)
            slot.start()
            self._subscribers[callback] = slot
            sub_count = len(self._subscribers)
            logger.debug(f"StreamChannel '{self.name}': Subscriber '{slot.callback_name}' added.")

        if self._on_subscriber_change is not None and sub_count is not None:
            try:
                self._on_subscriber_change(self.name, sub_count)
            except Exception as e:
                logger.exception(
                    f"StreamChannel '{self.name}': Error in on_subscriber_change callback: {e}"
                )

    def unsubscribe(self, callback: StreamCallback) -> None:
        '''
        :brief 取消订阅，停止该订阅者的工作线程并移除
        :param callback: 已注册的回调函数
        '''
        slot = None
        sub_count = None
        with self._sub_lock:
            slot = self._subscribers.pop(callback, None)
            if slot is not None:
                sub_count = len(self._subscribers)
                logger.debug(f"StreamChannel '{self.name}': Subscriber '{slot.callback_name}' removed.")

        if slot is not None:
            slot.stop()

        if self._on_subscriber_change is not None and sub_count is not None:
            try:
                self._on_subscriber_change(self.name, sub_count)
            except Exception as e:
                logger.exception(
                    f"StreamChannel '{self.name}': Error in on_subscriber_change callback: {e}"
                )

    def get_stats(self) -> dict:
        '''
        :brief 获取通道统计信息（含每个订阅者的队列状态）
        :return 包含 name, subscribers, subscriber_details, running 的字典
        '''
        with self._sub_lock:
            details = [
                {
                    'name': slot.callback_name,
                    'queue_size': slot.queue_size,
                    'max_size': slot.max_size,
                }
                for slot in self._subscribers.values()
            ]
            count = len(self._subscribers)
        return {
            'name': self.name,
            'subscribers': count,
            'subscriber_details': details,
            'running': self._running,
        }

    def close(self) -> None:
        '''
        :brief 关闭流通道，停止所有订阅者工作线程
        '''
        self._running = False
        with self._sub_lock:
            slots = list(self._subscribers.values())
            self._subscribers.clear()

        for slot in slots:
            slot.stop()

        logger.info(f"StreamChannel '{self.name}' closed.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')

    logger.info("--- Per-Subscriber Queue Demo ---")

    def on_sub_change(channel_name: str, count: int):
        logger.info(f"[SubChange] '{channel_name}' now has {count} subscriber(s)")

    video_stream = StreamChannel(
        name="cam_front", maxsize=5, drop_oldest=True,
        on_subscriber_change=on_sub_change,
    )

    counters = {'fast': 0, 'slow': 0}

    def fast_display(frame):
        '''快消费者：几乎无延迟'''
        counters['fast'] += 1

    def slow_yolo(frame):
        '''慢消费者：模拟 YOLO 推理 ~100ms'''
        time.sleep(0.1)
        counters['slow'] += 1
        logger.info(f"[YOLO] Processed frame {frame['id']}")

    video_stream.subscribe(fast_display)
    video_stream.subscribe(slow_yolo)

    logger.info("\n--- Streaming Started (Producer ~30 FPS) ---")
    for i in range(30):
        video_stream.publish({"id": i, "ts": time.time()})
        time.sleep(0.033)

    time.sleep(1.5)

    logger.info(f"\n--- Results ---")
    logger.info(f"fast_display processed: {counters['fast']} frames")
    logger.info(f"slow_yolo   processed: {counters['slow']} frames")
    logger.info(f"Stats: {video_stream.get_stats()}")

    logger.info("\n--- Closing Stream ---")
    video_stream.close()
    logger.info("--- Done ---")
