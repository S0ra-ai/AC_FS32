"""
定时器模块 - 管理1分钟倒计时
"""
import asyncio
import logging
from datetime import datetime
from typing import Optional, Callable

logger = logging.getLogger(__name__)

class WorkoutTimer:
    """运动定时器类"""
    
    def __init__(self, duration: int = 60):
        self.duration = duration  # 总时长（秒）
        self.remaining = duration  # 剩余时间
        self.is_running = False
        self.start_time = None
        self.end_time = None
        self._task: Optional[asyncio.Task] = None
        self._callback: Optional[Callable] = None
        
    async def start(self, callback: Optional[Callable] = None):
        """
        启动定时器
        callback: 每秒回调函数，接收剩余秒数参数
        """
        if self.is_running:
            logger.warning("定时器已在运行")
            return
        
        self.is_running = True
        self.start_time = datetime.utcnow()
        self.remaining = self.duration
        self._callback = callback
        
        logger.info(f"定时器启动，时长={self.duration}s")
        
        try:
            while self.is_running and self.remaining > 0:
                if callback:
                    await callback(self.remaining)
                
                await asyncio.sleep(1)
                self.remaining -= 1
                
                # 每10秒打印一次
                if self.remaining % 10 == 0:
                    logger.debug(f"倒计时: {self.remaining}s")
            
            if self.remaining <= 0:
                self.end_time = datetime.utcnow()
                logger.info("定时器结束：时间到")
                if callback:
                    await callback(0)
                
        except asyncio.CancelledError:
            logger.info("定时器被取消")
        finally:
            self.is_running = False
    
    def stop(self):
        """停止定时器"""
        self.is_running = False
        if self._task:
            self._task.cancel()
        logger.info("定时器已停止")
    
    def reset(self, new_duration: Optional[int] = None):
        """重置定时器"""
        self.stop()
        if new_duration:
            self.duration = new_duration
        self.remaining = self.duration
        self.start_time = None
        self.end_time = None
        self.is_running = False
        logger.info(f"定时器重置，时长={self.duration}s")
    
    def get_time_info(self) -> dict:
        """获取时间信息"""
        return {
            "duration": self.duration,
            "remaining": self.remaining,
            "elapsed": self.duration - self.remaining if self.start_time else 0,
            "is_running": self.is_running,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None
        }
