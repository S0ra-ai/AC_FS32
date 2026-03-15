'''
:brief 唤醒词检测音频流模块
:description
    提供唤醒词检测专用的音频流通道。
    基于 core.StreamChannel 实现，承载实时音频数据流。

:author s0ra
:date 2026/01/06
:version 0.1.0
:history
    0.1.0 - 2026/01/06
        :brief First Commit
'''
from __future__ import annotations
import logging
import threading
import queue
import time
from typing import TYPE_CHECKING, Any, Callable, List, Optional

if TYPE_CHECKING:
    pass

try:
    import pyaudio
    _PYAUDIO_AVAILABLE = True
except ImportError:
    pyaudio = None  # type: ignore
    _PYAUDIO_AVAILABLE = False


logger = logging.getLogger(__name__)

StreamCallback = Callable[[Any], None]


class AudioStreamChannel:
    '''
    :brief 音频流通道

    :desc 用于承载实时音频数据流。

    :attention
        架构约束：
            1. 实时性优先于完整性（允许丢帧）。
            2. 慢消费者不能拖垮快生产者。
            3. 线程安全。
            4. 不可回溯。
    '''

    def __init__(self, name: str, maxsize: int = 10, drop_oldest: bool = True):
        '''
        :brief 初始化音频流通道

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

        self._subscribers: List[StreamCallback] = []
        self._sub_lock = threading.RLock()

        self._queue: queue.Queue = queue.Queue(maxsize=maxsize)

        self._running = True
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            name=f"AudioStreamWorker-{name}",
            daemon=True
        )
        self._worker_thread.start()

    def publish(self, data: Any) -> None:
        '''
        :brief 发布音频数据到流通道

        :attention
            此方法是非阻塞的（或极短阻塞）
            如果缓冲区已满，将根据策略丢弃数据

        :args
            data (Any): 要发布的数据帧
        '''
        if not self._running:
            logger.warning(f"AudioStreamChannel '{self.name}' is closed. Cannot publish.")
            return

        try:
            self._queue.put(data, block=False)
        except queue.Full:
            if self._drop_oldest:
                try:
                    _ = self._queue.get_nowait()
                    self._queue.put(data, block=False)
                except (queue.Empty, queue.Full):
                    pass
            else:
                pass

    def subscribe(self, callback: StreamCallback) -> None:
        '''
        :brief 订阅音频数据流

        :args
            callback (StreamCallback): 数据接收回调函数
        '''
        with self._sub_lock:
            if callback not in self._subscribers:
                self._subscribers.append(callback)
                logger.debug(f"AudioStreamChannel '{self.name}': Subscriber added.")

    def unsubscribe(self, callback: StreamCallback) -> None:
        '''
        :brief 取消订阅

        :args
            callback (StreamCallback): 已注册的回调函数
        '''
        with self._sub_lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)
                logger.debug(f"AudioStreamChannel '{self.name}': Subscriber removed.")

    def close(self) -> None:
        '''
        :brief 关闭流通道，停止工作线程
        '''
        self._running = False
        try:
            self._queue.put(None, block=False)
        except queue.Full:
            pass

        if self._worker_thread.is_alive():
            self._worker_thread.join(timeout=1.0)
        logger.info(f"AudioStreamChannel '{self.name}' closed.")

    def _worker_loop(self) -> None:
        '''
        :brief 内部工作线程循环
        :desc 负责从队列取出数据并分发给所有订阅者
        '''
        while self._running:
            try:
                data = self._queue.get(timeout=0.5)

                if data is None:
                    continue

                with self._sub_lock:
                    callbacks = self._subscribers[:]

                for cb in callbacks:
                    try:
                        cb(data)
                    except Exception as e:
                        logger.exception(
                            f"AudioStreamChannel '{self.name}': Error in subscriber {cb.__name__}: {e}"
                        )

            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"AudioStreamChannel '{self.name}': Worker error: {e}")


class AudioStreamPublisher:
    '''
    :brief 音频流发布器

    :desc 通过麦克风录制音频并发布到 AudioStreamChannel。
    独立线程处理音频采集和发布。

    :example 使用示例
        ```python
        channel = AudioStreamChannel(name="wakeup_audio")
        publisher = AudioStreamPublisher(
            stream_channel=channel,
            sample_rate=16000,
            chunk_size=1024
        )
        publisher.start()
        # ... 使用完毕后
        publisher.stop()
        ```
    '''

    def __init__(
        self,
        stream_channel: AudioStreamChannel,
        sample_rate: int = 16000,
        channels: int = 1,
        chunk_size: int = 1024
    ):
        '''
        :brief 初始化音频流发布器

        :param stream_channel: 音频流通道
        :param sample_rate: 采样率
        :param channels: 通道数
        :param chunk_size: 块大小
        '''
        self.stream_channel = stream_channel
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size

        self._pyaudio: Optional[pyaudio.PyAudio] = None
        self._stream = None
        self._running = False
        self._publish_thread: Optional[threading.Thread] = None

    def start(self) -> bool:
        '''
        :brief 开始录制并发布音频流

        :return: 是否成功启动
        '''
        if self._running:
            logger.warning("AudioStreamPublisher already running.")
            return True

        try:
            self._pyaudio = pyaudio.PyAudio()

            self._stream = self._pyaudio.open(
                format=pyaudio.paInt16,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size
            )

            self._running = True
            self._publish_thread = threading.Thread(
                target=self._publish_loop,
                daemon=True
            )
            self._publish_thread.start()

            logger.info(
                f"AudioStreamPublisher started: "
                f"sample_rate={self.sample_rate}, "
                f"chunk_size={self.chunk_size}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to start AudioStreamPublisher: {e}")
            self._cleanup()
            return False

    def _publish_loop(self) -> None:
        '''
        :brief 音频数据发布循环
        '''
        logger.info("Audio publish loop started.")

        while self._running:
            try:
                data = self._stream.read(self.chunk_size, exception_on_overflow=False)
                self.stream_channel.publish(data)
            except Exception as e:
                logger.error(f"Error in publish loop: {e}")
                break

        logger.info("Audio publish loop stopped.")

    def stop(self) -> bool:
        '''
        :brief 停止音频流发布

        :return: 是否成功停止
        '''
        if not self._running:
            return True

        self._running = False

        if self._publish_thread:
            self._publish_thread.join(timeout=1.0)

        self._cleanup()

        logger.info("AudioStreamPublisher stopped.")
        return True

    def _cleanup(self) -> None:
        '''
        :brief 清理资源
        '''
        if self._stream:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

        if self._pyaudio:
            try:
                self._pyaudio.terminate()
            except Exception:
                pass
            self._pyaudio = None


class AudioStreamSubscriber:
    '''
    :brief 音频流订阅者

    :desc 订阅 AudioStreamChannel 接收音频数据。
    提供回调机制处理接收到的音频数据。

    :example 使用示例
        ```python
        channel = AudioStreamChannel(name="wakeup_audio")
        subscriber = AudioStreamSubscriber(
            stream_channel=channel,
            callback=process_audio
        )
        # ...
        subscriber.close()
        ```
    '''

    def __init__(
        self,
        stream_channel: AudioStreamChannel,
        callback: Optional[StreamCallback] = None,
        max_queue_size: int = 5
    ):
        '''
        :brief 初始化音频流订阅者

        :param stream_channel: 音频流通道
        :param callback: 音频数据回调函数
        :param max_queue_size: 内部队列最大容量
        '''
        self.stream_channel = stream_channel
        self._callback = callback
        self._audio_queue: queue.Queue = queue.Queue(maxsize=max_queue_size)
        self._running = True

        self.stream_channel.subscribe(self._on_audio_data)
        logger.info(f"Subscribed to AudioStreamChannel '{stream_channel.name}'")

    def _on_audio_data(self, audio_data: bytes) -> None:
        '''
        :brief 音频数据回调处理

        :param audio_data: 音频数据
        '''
        if not self._running:
            return

        try:
            if self._audio_queue.full():
                try:
                    self._audio_queue.get_nowait()
                except queue.Empty:
                    pass
            self._audio_queue.put_nowait(audio_data)

            if self._callback:
                try:
                    self._callback(audio_data)
                except Exception as e:
                    logger.error(f"Error in audio callback: {e}")

        except Exception as e:
            logger.error(f"Error processing audio data: {e}")

    def get_audio_data(self, timeout: float = 0.1) -> Optional[bytes]:
        '''
        :brief 获取音频数据

        :param timeout: 超时时间
        :return: 音频数据或None
        '''
        try:
            return self._audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self) -> None:
        '''
        :brief 关闭订阅
        '''
        self._running = False
        self.stream_channel.unsubscribe(self._on_audio_data)
        logger.info("AudioStreamSubscriber closed.")


__all__ = [
    'AudioStreamChannel',
    'AudioStreamPublisher',
    'AudioStreamSubscriber',
]
