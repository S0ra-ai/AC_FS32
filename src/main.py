'''
:brief 主程序入口
:description
    系统启动入口，负责初始化核心组件、硬件抽象层及业务逻辑。

:author k1d

:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief First Commit
'''
import sys
import time
import threading
from pathlib import Path
from typing import Dict, Optional

# 添加 src 到 path
sys.path.append(str(Path(__file__).parent))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel
from core.hal import VideoDeviceManager, Camera, AudioDeviceManager, AudioInput, AudioOutput
from core.pub_event import VideoStreamControlEvent, AudioInputStreamControlEvent, AudioOutputStreamControlEvent
from sub.logger import Logger

class MainController:
    '''
    :brief 主控类
    :desc
        负责系统初始化、资源调度及硬件生命周期管理。
    '''
    def __init__(self):
        # 1. 初始化核心基础设施
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        
        # 2. 初始化日志系统
        self.logger_mod = Logger(self.event_bus, self.state_store, self.data_buffer, None)
        self.logger_mod.initialize(default_level="INFO")
        self.logger = Logger.get_logger("MainController")
        
        self.logger.info("Initializing System...")

        # 3. 创建实时数据流通道 (Topics)
        self.channels: Dict[str, StreamChannel] = {
            "video_stream": StreamChannel("video_stream", maxsize=2),
            "audio_input": StreamChannel("audio_input", maxsize=10),
            "audio_output": StreamChannel("audio_output", maxsize=10)
        }
        
        # 硬件实例
        self.camera: Optional[Camera] = None
        self.mic: Optional[AudioInput] = None
        self.speaker: Optional[AudioOutput] = None
        
        # 线程控制
        self.running = False
        self.threads = []
        
        # 硬件状态标志
        self.video_enabled = False
        self.audio_in_enabled = False
        self.audio_out_enabled = False

        # 订阅控制事件
        self.event_bus.subscribe(VideoStreamControlEvent, self._on_video_control)
        self.event_bus.subscribe(AudioInputStreamControlEvent, self._on_audio_in_control)
        self.event_bus.subscribe(AudioOutputStreamControlEvent, self._on_audio_out_control)

    def setup_hardware(self):
        '''
        :brief 初始化硬件对象
        :desc 扫描并选择默认的音视频设备，但不立即打开。
        '''
        self.logger.info("Scanning hardware...")
        
        # --- 视频设备 ---
        cameras = VideoDeviceManager.list_devices()
        if cameras:
            cam_info = cameras[0]
            self.logger.info(f"Selected Camera: {cam_info['name']}")
            self.camera = Camera(device_id=cam_info['id'])
        else:
            self.logger.warning("No camera found.")

        # --- 音频设备 ---
        audio_mgr = AudioDeviceManager()
        input_devices = audio_mgr.list_input_devices()
        output_devices = audio_mgr.list_output_devices()
        
        if input_devices:
            mic_info = input_devices[0]
            self.logger.info(f"Selected Mic: {mic_info['name']}")
            # 使用默认采样率 44100，如果设备不支持，可能需要动态获取
            rate = int(mic_info.get('rate', 44100))
            self.mic = AudioInput(device_id=mic_info['id'], rate=rate)
        else:
            self.logger.warning("No microphone found.")
            
        if output_devices:
            spk_info = output_devices[0]
            self.logger.info(f"Selected Speaker: {spk_info['name']}")
            rate = int(spk_info.get('rate', 44100))
            self.speaker = AudioOutput(device_id=spk_info['id'], rate=rate)
        else:
            self.logger.warning("No speaker found.")
            
        audio_mgr.terminate()

    def set_camera(self, device_id):
        '''
        :brief 切换摄像头
        '''
        if self.camera:
            self.camera.close()
        self.camera = Camera(device_id=device_id)
        self.logger.info(f"Switched to Camera ID: {device_id}")

    def set_microphone(self, device_id, rate=44100):
        '''
        :brief 切换麦克风
        '''
        if self.mic:
            self.mic.close()
        self.mic = AudioInput(device_id=device_id, rate=rate)
        self.logger.info(f"Switched to Mic ID: {device_id} (Rate: {rate})")

    def set_log_level(self, level: str):
        '''
        :brief 切换日志等级
        :param level: 日志等级，可选值：DEBUG, INFO, WARNING, ERROR, CRITICAL
        '''
        from sub.logger.events import LogLevelChangeEvent
        self.event_bus.publish(LogLevelChangeEvent(level=level.upper()))

    def start(self):
        '''
        :brief 启动系统主循环
        :desc 启动后台硬件工作线程，等待控制事件。
        '''
        self.running = True
        self.logger.info("System Started. Waiting for control events...")
        
        # 绑定音频输出流消费者
        self.channels["audio_output"].subscribe(self._play_audio_callback)

        # 启动后台线程来处理硬件IO
        if self.camera:
            t = threading.Thread(target=self._video_worker, name="HAL-Camera", daemon=True)
            self.threads.append(t)
            t.start()
            
        if self.mic:
            t = threading.Thread(target=self._audio_in_worker, name="HAL-Mic", daemon=True)
            self.threads.append(t)
            t.start()
            
        if self.speaker:
            t = threading.Thread(target=self._audio_out_worker, name="HAL-Speaker", daemon=True)
            self.threads.append(t)
            t.start()

    def stop(self):
        '''
        :brief 停止系统
        :desc 关闭所有硬件设备和线程。
        '''
        self.running = False
        self.video_enabled = False
        self.audio_in_enabled = False
        self.audio_out_enabled = False
        
        # 解绑音频输出流消费者
        self.channels["audio_output"].unsubscribe(self._play_audio_callback)

        for t in self.threads:
            t.join(timeout=1.0)
        
        if self.camera: self.camera.close()
        if self.mic: self.mic.close()
        if self.speaker: self.speaker.close()
        self.logger.info("System Stopped.")

    # --- Event Handlers ---

    def _on_video_control(self, event: VideoStreamControlEvent):
        '''
        :brief 处理视频流控制事件
        '''
        if event.action == "start":
            self.logger.info(f"Starting Video Stream ({event.width}x{event.height} @ {event.fps}fps)")
            # 可以在这里重新配置摄像头参数
            if self.camera:
                self.camera.width = event.width
                self.camera.height = event.height
                self.camera.fps = event.fps
            self.video_enabled = True
        elif event.action == "stop":
            self.logger.info("Stopping Video Stream")
            self.video_enabled = False

    def _on_audio_in_control(self, event: AudioInputStreamControlEvent):
        '''
        :brief 处理音频输入流控制事件
        '''
        if event.action == "start":
            self.logger.info("Starting Audio Input")
            self.audio_in_enabled = True
        elif event.action == "stop":
            self.logger.info("Stopping Audio Input")
            self.audio_in_enabled = False

    def _on_audio_out_control(self, event: AudioOutputStreamControlEvent):
        '''
        :brief 处理音频输出流控制事件
        '''
        if event.action == "start":
            self.logger.info("Starting Audio Output")
            self.audio_out_enabled = True
        elif event.action == "stop":
            self.logger.info("Stopping Audio Output")
            self.audio_out_enabled = False

    # --- Workers ---

    def _video_worker(self):
        '''
        :brief 视频采集工作线程
        '''
        channel = self.channels["video_stream"]
        camera = self.camera
        if not camera:
            return

        while self.running:
            if self.video_enabled:
                if not camera._is_open:
                    if not camera.open():
                        time.sleep(1)
                        continue
                
                ret, frame = camera.read()
                if ret:
                    channel.publish(frame)
                time.sleep(0.03)
            else:
                if camera._is_open:
                    camera.close()
                time.sleep(0.1)

    def _audio_in_worker(self):
        '''
        :brief 音频采集工作线程
        '''
        channel = self.channels["audio_input"]
        mic = self.mic
        if not mic:
            return

        while self.running:
            if self.audio_in_enabled:
                if not mic._is_open:
                    if not mic.open():
                        time.sleep(1)
                        continue
                
                data = mic.read()
                if data:
                    channel.publish(data)
            else:
                if mic._is_open:
                    mic.close()
                time.sleep(0.1)

    def _audio_out_worker(self):
        '''
        :brief 音频播放工作线程
        '''
        speaker = self.speaker
        if not speaker:
            return
        
        while self.running:
            if self.audio_out_enabled:
                if not speaker._is_open:
                    speaker.open()
            else:
                if speaker._is_open:
                    speaker.close()
            time.sleep(0.1)

    def _play_audio_callback(self, data):
        '''
        :brief 音频播放回调
        '''
        if self.audio_out_enabled and self.speaker and self.speaker._is_open:
            self.speaker.write(data)

main = MainController()
main.setup_hardware()
main.start()
