"""
状态机模块 - 管理运动任务的生命周期
状态流转：
    IDLE -> COUNTING -> FINISHED -> IDLE
              |  (超时/完成)
              v
          FINISHED
"""
from enum import Enum
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class WorkoutState(Enum):
    """运动状态枚举"""
    IDLE = "idle"           # 空闲状态，等待开始
    COUNTING = "counting"   # 计数中
    FINISHED = "finished"   # 完成
    ABORTED = "aborted"     # 异常中止

class StateMachine:
    """状态机类"""
    
    def __init__(self):
        self.current_state = WorkoutState.IDLE
        self.start_time = None
        self.end_time = None
        self.duration_limit = 60  # 默认60秒
        self.target_count = 30     # 默认30个
        self.current_count = 0
        self.task_id = None
        self.device_id = None
        self.user_id = None
        
    def start(self, task_id: str, device_id: str, user_id: str, 
              duration_limit: int = 60, target_count: int = 30) -> bool:
        """
        开始任务
        返回: True=成功, False=失败（状态不对）
        """
        if self.current_state != WorkoutState.IDLE:
            logger.warning(f"无法开始：当前状态为 {self.current_state.value}")
            return False
        
        self.task_id = task_id
        self.device_id = device_id
        self.user_id = user_id
        self.duration_limit = duration_limit
        self.target_count = target_count
        self.current_count = 0
        self.start_time = datetime.utcnow()
        self.current_state = WorkoutState.COUNTING
        
        logger.info(f"任务 {task_id} 开始：设备={device_id}，用户={user_id}，"
                   f"时长={duration_limit}s，目标={target_count}个")
        return True
    
    def update_count(self, new_count: int) -> dict:
        """
        更新当前计数
        返回: 状态信息字典
        """
        if self.current_state != WorkoutState.COUNTING:
            return {
                "state": self.current_state.value,
                "count": self.current_count,
                "message": "不在计数状态"
            }
        
        self.current_count = new_count
        
        # 检查是否达到目标
        if self.current_count >= self.target_count:
            return self.finish("达到目标数量")
        
        # 检查是否超时
        if self.is_timeout():
            return self.finish("超时结束")
        
        return {
            "state": self.current_state.value,
            "count": self.current_count,
            "target": self.target_count,
            "elapsed": self.get_elapsed_seconds(),
            "remaining_time": max(0, self.duration_limit - self.get_elapsed_seconds())
        }
    
    def is_timeout(self) -> bool:
        """检查是否超时"""
        if not self.start_time:
            return False
        elapsed = (datetime.utcnow() - self.start_time).total_seconds()
        return elapsed >= self.duration_limit
    
    def get_elapsed_seconds(self) -> int:
        """获取已过去的秒数"""
        if not self.start_time:
            return 0
        return int((datetime.utcnow() - self.start_time).total_seconds())
    
    def finish(self, reason: str = "正常完成") -> dict:
        """完成任务"""
        if self.current_state == WorkoutState.COUNTING:
            self.current_state = WorkoutState.FINISHED
            self.end_time = datetime.utcnow()
            
            result = {
                "state": self.current_state.value,
                "count": self.current_count,
                "target": self.target_count,
                "elapsed": self.get_elapsed_seconds(),
                "reason": reason,
                "task_id": self.task_id
            }
            
            logger.info(f"任务 {self.task_id} 完成：{reason}，"
                       f"计数={self.current_count}/{self.target_count}，"
                       f"用时={self.get_elapsed_seconds()}s")
            return result
        
        return {
            "state": self.current_state.value,
            "count": self.current_count,
            "message": "无法完成：当前状态不正确"
        }
    
    def abort(self, reason: str = "异常中止") -> dict:
        """中止任务"""
        self.current_state = WorkoutState.ABORTED
        self.end_time = datetime.utcnow()
        
        logger.warning(f"任务 {self.task_id} 中止：{reason}")
        return {
            "state": self.current_state.value,
            "reason": reason,
            "count": self.current_count,
            "task_id": self.task_id
        }
    
    def reset(self) -> None:
        """重置状态机"""
        self.current_state = WorkoutState.IDLE
        self.start_time = None
        self.end_time = None
        self.current_count = 0
        self.task_id = None
        logger.info("状态机已重置")
    
    def get_state_info(self) -> dict:
        """获取当前状态信息"""
        return {
            "state": self.current_state.value,
            "task_id": self.task_id,
            "device_id": self.device_id,
            "user_id": self.user_id,
            "current_count": self.current_count,
            "target_count": self.target_count,
            "elapsed": self.get_elapsed_seconds() if self.start_time else 0,
            "duration_limit": self.duration_limit,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None
        }
