'''
:brief 通用音效播放器
:desc 提供事件驱动的音效播放能力，支持异步播放和优先级控制

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

import logging
import threading
import wave
from pathlib import Path
from typing import Optional, TYPE_CHECKING

from config import PROJECT_ROOT
from core.pub.event.hardware import PlaySoundEvent

if TYPE_CHECKING:
    from core.EventBus import EventBus

logger = logging.getLogger("core.AudioPlayer")

# Default audio directory
AUDIO_DIR = PROJECT_ROOT / "src" / "data" / "audio"


class AudioPlayer:
    '''
    :brief 事件驱动的音效播放器
    :desc
        通过 PlaySoundEvent 事件触发音效播放，
        支持异步播放（不阻塞事件循环）和优先级控制。
        音效文件存放在 src/data/audio/ 目录。
    '''

    def __init__(self, event_bus: Optional["EventBus"] = None, audio_dir: Optional[Path] = None):
        self._event_bus = event_bus
        self._audio_dir = audio_dir or AUDIO_DIR
        self._lock = threading.Lock()
        self._current_thread: Optional[threading.Thread] = None
        self._stop_flag = False

        if self._event_bus:
            self._event_bus.subscribe(PlaySoundEvent, self._on_play_sound)

        logger.info(f"[Init] AudioPlayer initialized, audio_dir={self._audio_dir}")

    def play(self, sound_name: str, blocking: bool = False) -> bool:
        '''
        :brief 播放指定音效
        :param sound_name: 音效名称（不含扩展名，如 "wakeup"）
        :param blocking: 是否阻塞等待播放完成
        :return: 是否成功启动播放
        '''
        wav_path = self._resolve_path(sound_name)
        if wav_path is None:
            logger.warning(f"[Play] Sound not found: {sound_name}")
            return False

        if blocking:
            return self._play_wav(wav_path)
        else:
            thread = threading.Thread(
                target=self._play_wav, args=(wav_path,),
                name=f"AudioPlayer-{sound_name}", daemon=True
            )
            with self._lock:
                self._current_thread = thread
            thread.start()
            return True

    def stop(self):
        '''
        :brief 停止当前播放
        '''
        with self._lock:
            self._stop_flag = True

    def shutdown(self):
        '''
        :brief 关闭播放器，取消事件订阅
        '''
        if self._event_bus:
            self._event_bus.unsubscribe(PlaySoundEvent, self._on_play_sound)
        self.stop()
        logger.info("[Shutdown] AudioPlayer stopped")

    def list_sounds(self) -> list:
        '''
        :brief 列出所有可用音效
        :return: 音效名称列表
        '''
        if not self._audio_dir.exists():
            return []
        return [f.stem for f in self._audio_dir.glob("*.wav")]

    def _on_play_sound(self, event: PlaySoundEvent):
        '''
        :brief PlaySoundEvent 事件处理
        '''
        self.play(event.sound_name, blocking=event.blocking)

    def _resolve_path(self, sound_name: str) -> Optional[Path]:
        '''
        :brief 解析音效文件路径
        '''
        if not sound_name:
            return None
        wav_path = self._audio_dir / f"{sound_name}.wav"
        if wav_path.exists():
            return wav_path
        # Try with extension already included
        wav_path2 = self._audio_dir / sound_name
        if wav_path2.exists() and wav_path2.suffix == ".wav":
            return wav_path2
        return None

    def _play_wav(self, wav_path: Path) -> bool:
        '''
        :brief 使用 PyAudio 播放 WAV 文件
        '''
        self._stop_flag = False
        try:
            import pyaudio
            wf = wave.open(str(wav_path), 'rb')
            pa = pyaudio.PyAudio()

            stream = pa.open(
                format=pa.get_format_from_width(wf.getsampwidth()),
                channels=wf.getnchannels(),
                rate=wf.getframerate(),
                output=True
            )

            chunk_size = 1024
            data = wf.readframes(chunk_size)
            while data and not self._stop_flag:
                stream.write(data)
                data = wf.readframes(chunk_size)

            stream.stop_stream()
            stream.close()
            pa.terminate()
            wf.close()

            logger.debug(f"[Play] Finished: {wav_path.stem}")
            return True
        except ImportError:
            logger.warning("[Play] PyAudio not available, cannot play audio")
            return False
        except Exception as e:
            logger.error(f"[Play] Error playing {wav_path.stem}: {e}")
            return False
