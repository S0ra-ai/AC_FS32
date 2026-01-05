'''
:brief 实时音视频流控制与显示 GUI
:description
    使用 Tkinter 构建的测试界面，包含：
    1. 实时视频流显示区域
    2. 实时音频输入音量 (dB) 显示条
    3. 视频流开启/关闭控制按钮
    4. 音频输入流开启/关闭控制按钮
    
    演示了如何集成 MainController、StreamChannel 和 GUI 事件循环。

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
import numpy as np
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from pathlib import Path

# 添加 src 到 path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from sub.logger import Logger
from main import MainController
from core.pub_event import VideoStreamControlEvent, AudioInputStreamControlEvent
from core.hal.hal_win import VideoDeviceManager, AudioDeviceManager

# 获取 logger 实例
logger = Logger.get_logger("TestGUIControl")

class MediaGUI:
    def __init__(self, root, controller):
        self.root = root
        self.controller = controller
        self.root.title("StreamChannel Control Panel")
        self.root.geometry("800x700")
        
        # 状态标志
        self.video_active = False
        self.audio_active = False
        
        # 数据队列
        self.video_queue = queue.Queue(maxsize=2)
        self.audio_queue = queue.Queue(maxsize=10)
        
        # 获取设备列表
        self.cameras = VideoDeviceManager.list_devices()
        
        audio_mgr = AudioDeviceManager()
        self.mics = audio_mgr.list_input_devices()
        audio_mgr.terminate()
        
        # 初始化界面
        self._setup_ui()
        
        # 订阅通道
        if "video_stream" in self.controller.channels:
            self.controller.channels["video_stream"].subscribe(self._on_video_frame)
        
        if "audio_input" in self.controller.channels:
            self.controller.channels["audio_input"].subscribe(self._on_audio_data)
            
        # 启动定时刷新任务
        self.root.after(10, self._update_ui_loop)

    def _setup_ui(self):
        # --- 设备选择区 ---
        device_frame = ttk.LabelFrame(self.root, text="Device Selection", padding=10)
        device_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # 摄像头选择
        ttk.Label(device_frame, text="Camera:").pack(side=tk.LEFT, padx=5)
        self.combo_camera = ttk.Combobox(device_frame, state="readonly", width=30)
        self.combo_camera['values'] = [f"{c['name']} (ID: {c['id']})" for c in self.cameras]
        if self.cameras:
            self.combo_camera.current(0)
        self.combo_camera.pack(side=tk.LEFT, padx=5)
        self.combo_camera.bind("<<ComboboxSelected>>", self._on_camera_changed)
        
        # 麦克风选择
        ttk.Label(device_frame, text="Mic:").pack(side=tk.LEFT, padx=5)
        self.combo_mic = ttk.Combobox(device_frame, state="readonly", width=30)
        self.combo_mic['values'] = [f"{m['name']} (ID: {m['id']})" for m in self.mics]
        if self.mics:
            self.combo_mic.current(0)
        self.combo_mic.pack(side=tk.LEFT, padx=5)
        self.combo_mic.bind("<<ComboboxSelected>>", self._on_mic_changed)

        # --- 顶部控制区 ---
        control_frame = ttk.LabelFrame(self.root, text="Controls", padding=10)
        control_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # 视频控制按钮
        self.btn_video_start = ttk.Button(control_frame, text="Start Video", command=self.start_video)
        self.btn_video_start.pack(side=tk.LEFT, padx=5)
        
        self.btn_video_stop = ttk.Button(control_frame, text="Stop Video", command=self.stop_video, state=tk.DISABLED)
        self.btn_video_stop.pack(side=tk.LEFT, padx=5)
        
        # 分隔符
        ttk.Separator(control_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        
        # 音频控制按钮
        self.btn_audio_start = ttk.Button(control_frame, text="Start Audio In", command=self.start_audio)
        self.btn_audio_start.pack(side=tk.LEFT, padx=5)
        
        self.btn_audio_stop = ttk.Button(control_frame, text="Stop Audio In", command=self.stop_audio, state=tk.DISABLED)
        self.btn_audio_stop.pack(side=tk.LEFT, padx=5)

        # --- 中间视频显示区 ---
        video_frame = ttk.LabelFrame(self.root, text="Video Feed", padding=5)
        video_frame.pack(expand=True, fill=tk.BOTH, padx=10, pady=5)
        
        self.lbl_video = ttk.Label(video_frame, text="No Signal", anchor=tk.CENTER)
        self.lbl_video.pack(expand=True, fill=tk.BOTH)
        
        # --- 底部音频显示区 ---
        audio_frame = ttk.LabelFrame(self.root, text="Audio Input Level (dB)", padding=10)
        audio_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.progress_audio = ttk.Progressbar(audio_frame, orient=tk.HORIZONTAL, length=100, mode='determinate')
        self.progress_audio.pack(fill=tk.X)
        
        self.lbl_db = ttk.Label(audio_frame, text="- Inf dB")
        self.lbl_db.pack()

    # --- 事件处理 ---
    
    def _on_camera_changed(self, event):
        idx = self.combo_camera.current()
        if idx >= 0:
            cam_info = self.cameras[idx]
            logger.info(f"Switching to Camera: {cam_info['name']}")
            # 如果视频正在运行，先停止再切换
            was_active = self.video_active
            if was_active:
                self.stop_video()
            
            self.controller.set_camera(cam_info['id'])
            
            if was_active:
                self.start_video()

    def _on_mic_changed(self, event):
        idx = self.combo_mic.current()
        if idx >= 0:
            mic_info = self.mics[idx]
            logger.info(f"Switching to Mic: {mic_info['name']}")
            # 如果音频正在运行，先停止再切换
            was_active = self.audio_active
            if was_active:
                self.stop_audio()
            
            rate = int(mic_info.get('rate', 44100))
            self.controller.set_microphone(mic_info['id'], rate=rate)
            
            if was_active:
                self.start_audio()

    
    def start_video(self):
        logger.info("Requesting Video Start...")
        self.controller.event_bus.publish(VideoStreamControlEvent(action="start"))
        self.video_active = True
        self.btn_video_start.config(state=tk.DISABLED)
        self.btn_video_stop.config(state=tk.NORMAL)

    def stop_video(self):
        logger.info("Requesting Video Stop...")
        self.controller.event_bus.publish(VideoStreamControlEvent(action="stop"))
        self.video_active = False
        self.btn_video_start.config(state=tk.NORMAL)
        self.btn_video_stop.config(state=tk.DISABLED)
        self.lbl_video.config(image='', text="Video Stopped")

    def start_audio(self):
        logger.info("Requesting Audio Start...")
        self.controller.event_bus.publish(AudioInputStreamControlEvent(action="start"))
        self.audio_active = True
        self.btn_audio_start.config(state=tk.DISABLED)
        self.btn_audio_stop.config(state=tk.NORMAL)

    def stop_audio(self):
        logger.info("Requesting Audio Stop...")
        self.controller.event_bus.publish(AudioInputStreamControlEvent(action="stop"))
        self.audio_active = False
        self.btn_audio_start.config(state=tk.NORMAL)
        self.btn_audio_stop.config(state=tk.DISABLED)
        self.progress_audio['value'] = 0
        self.lbl_db.config(text="- Inf dB")

    # --- 数据回调 (Worker Thread) ---

    def _on_video_frame(self, frame):
        if not self.video_active: return
        try:
            if self.video_queue.full():
                self.video_queue.get_nowait()
            self.video_queue.put_nowait(frame)
        except: pass

    def _on_audio_data(self, data):
        if not self.audio_active: return
        try:
            # 计算 dB
            audio_array = np.frombuffer(data, dtype=np.int16)
            if len(audio_array) == 0: return
            
            rms = np.sqrt(np.mean(audio_array.astype(np.float32)**2))
            db = 20 * np.log10(rms) if rms > 0 else -100
            
            if self.audio_queue.full():
                self.audio_queue.get_nowait()
            self.audio_queue.put_nowait(db)
        except: pass

    # --- UI 刷新循环 (Main Thread) ---

    def _update_ui_loop(self):
        # 1. 更新视频
        try:
            frame = self.video_queue.get_nowait()
            
            # OpenCV BGR -> PIL RGB
            cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(cv2image)
            
            # 调整大小以适应窗口 (保持比例)
            display_w = self.lbl_video.winfo_width()
            display_h = self.lbl_video.winfo_height()
            
            if display_w > 10 and display_h > 10:
                img.thumbnail((display_w, display_h))
                
            imgtk = ImageTk.PhotoImage(image=img)
            self.lbl_video.imgtk = imgtk # 防止被垃圾回收
            self.lbl_video.config(image=imgtk, text="")
        except queue.Empty:
            pass
        except Exception as e:
            logger.error(f"Video update error: {e}")

        # 2. 更新音频
        try:
            db = self.audio_queue.get_nowait()
            # 映射 dB 到进度条 (假设范围 -60dB 到 0dB)
            # -60 -> 0, 0 -> 100
            val = max(0, min(100, (db + 60) * (100/60)))
            self.progress_audio['value'] = val
            self.lbl_db.config(text=f"{db:.1f} dB")
        except queue.Empty:
            pass

        # 循环调用
        self.root.after(30, self._update_ui_loop)

    def on_close(self):
        logger.info("Closing...")
        self.stop_video()
        self.stop_audio()
        self.controller.stop()
        self.root.destroy()
        sys.exit(0)

if __name__ == "__main__":
    # 1. 初始化主控
    logger.info(">>> Initializing System...")
    controller = MainController()
    controller.setup_hardware()
    controller.start()

    # 2. 启动 GUI
    root = tk.Tk()
    app = MediaGUI(root, controller)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    
    try:
        root.mainloop()
    except KeyboardInterrupt:
        app.on_close()
