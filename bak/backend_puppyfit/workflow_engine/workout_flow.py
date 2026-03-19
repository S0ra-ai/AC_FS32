"""
运动工作流主模块 - 整合状态机和定时器
"""
import asyncio
import logging
from typing import Optional, Dict, Any
from datetime import datetime

from .state_machine import StateMachine, WorkoutState
from .timer import WorkoutTimer
from monitor.realtime_push import push_service

logger = logging.getLogger(__name__)

class WorkoutFlow:
    """运动工作流类"""
    
    def __init__(self):
        self.state_machine = StateMachine()
        self.timer = WorkoutTimer()
        self._count_task: Optional[asyncio.Task] = None
        self.count_callback: Optional[callable] = None
        self.device_id: Optional[str] = None
        self.user_id: Optional[str] = None
        
    async def start_task(self, task_id: str, device_id: str, user_id: str,
                        duration_limit: int = 60, target_count: int = 30) -> Dict[str, Any]:
        """
        开始新任务
        """
        self.device_id = device_id
        self.user_id = user_id
        
        # 启动状态机
        success = self.state_machine.start(
            task_id=task_id,
            device_id=device_id,
            user_id=user_id,
            duration_limit=duration_limit,
            target_count=target_count
        )
        
        if not success:
            return {
                "success": False,
                "error": f"无法启动：当前状态为 {self.state_machine.current_state.value}"
            }
        
        # 推送状态变化
        await push_service.push_state_change(
            device_id=device_id,
            user_id=user_id,
            old_state="idle",
            new_state="counting"
        )
        
        # 启动定时器
        self.timer = WorkoutTimer(duration_limit)
        
        # 在新任务中运行定时器
        async def timer_callback(remaining: int):
            if remaining == 0:
                # 时间到，自动结束
                result = await self.finish_task("timeout")
                # 推送任务完成
                await push_service.push_workout_finished(
                    device_id=device_id,
                    user_id=user_id,
                    final_count=self.state_machine.current_count,
                    target=target_count,
                    reason="timeout"
                )
            elif self.count_callback:
                # 每秒回调，可用于更新前端
                await self.count_callback({
                    "type": "timer_tick",
                    "remaining": remaining,
                    "count": self.state_machine.current_count
                })
        
        self._count_task = asyncio.create_task(self.timer.start(timer_callback))
        
        logger.info(f"✅ 任务 {task_id} 启动成功: device={device_id}, user={user_id}")
        
        return {
            "success": True,
            "task_id": task_id,
            "state": self.state_machine.get_state_info()
        }
    
    async def update_count(self, new_count: int) -> Dict[str, Any]:
        """
        更新计数（由硬件或算法调用）
        """
        old_count = self.state_machine.current_count
        result = self.state_machine.update_count(new_count)
        
        # 如果有计数变化，推送更新
        if result.get('state') == WorkoutState.COUNTING.value:
            # 推送实时计数
            await push_service.push_count_update(
                device_id=self.device_id,
                user_id=self.user_id,
                count=new_count,
                target=self.state_machine.target_count
            )
            
            # 如果计数有增加，可以记录增量
            if new_count > old_count:
                logger.debug(f"📈 计数增加: {old_count} -> {new_count}")
        
        # 如果任务完成，推送完成消息
        if result.get('state') == WorkoutState.FINISHED.value:
            self.timer.stop()
            reason = result.get('reason', 'completed')
            
            await push_service.push_workout_finished(
                device_id=self.device_id,
                user_id=self.user_id,
                final_count=new_count,
                target=self.state_machine.target_count,
                reason=reason
            )
            
            # 推送状态变化
            await push_service.push_state_change(
                device_id=self.device_id,
                user_id=self.user_id,
                old_state="counting",
                new_state="finished"
            )
            
            logger.info(f"🏆 任务完成: {self.device_id} {new_count}/{self.state_machine.target_count}")
        
        return result
    
    async def finish_task(self, reason: str = "正常完成") -> Dict[str, Any]:
        """
        手动结束任务
        """
        old_state = self.state_machine.current_state.value
        self.timer.stop()
        result = self.state_machine.finish(reason)
        
        # 推送任务完成
        await push_service.push_workout_finished(
            device_id=self.device_id,
            user_id=self.user_id,
            final_count=self.state_machine.current_count,
            target=self.state_machine.target_count,
            reason=reason
        )
        
        # 推送状态变化
        await push_service.push_state_change(
            device_id=self.device_id,
            user_id=self.user_id,
            old_state=old_state,
            new_state="finished"
        )
        
        if self.count_callback:
            await self.count_callback({
                "type": "finished",
                "count": self.state_machine.current_count,
                "reason": reason
            })
        
        logger.info(f"🛑 任务手动结束: {self.device_id}, 原因={reason}")
        
        return result
    
    async def abort_task(self, reason: str = "异常中止") -> Dict[str, Any]:
        """
        中止任务
        """
        old_state = self.state_machine.current_state.value
        self.timer.stop()
        result = self.state_machine.abort(reason)
        
        # 推送状态变化
        await push_service.push_state_change(
            device_id=self.device_id,
            user_id=self.user_id,
            old_state=old_state,
            new_state="aborted"
        )
        
        # 推送告警
        await push_service.push_alert(
            device_id=self.device_id,
            user_id=self.user_id,
            alert_type="workflow_aborted",
            message_text=f"任务异常中止: {reason}"
        )
        
        logger.warning(f"⚠️ 任务中止: {self.device_id}, 原因={reason}")
        
        return result
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取当前状态
        """
        state_info = self.state_machine.get_state_info()
        time_info = self.timer.get_time_info()
        
        return {
            **state_info,
            "timer": time_info,
            "device_id": self.device_id,
            "user_id": self.user_id
        }
    
    def set_count_callback(self, callback: callable):
        """设置计数回调函数"""
        self.count_callback = callback
    
    async def reset(self):
        """重置工作流"""
        old_state = self.state_machine.current_state.value
        self.state_machine.reset()
        self.timer.reset()
        
        # 推送状态变化
        await push_service.push_state_change(
            device_id=self.device_id,
            user_id=self.user_id,
            old_state=old_state,
            new_state="idle"
        )
        
        logger.info(f"🔄 工作流已重置: {self.device_id}")
    
    async def pause(self):
        """暂停任务（预留功能）"""
        if self.state_machine.current_state == WorkoutState.COUNTING:
            self.timer.pause()
            logger.info(f"⏸️ 任务暂停: {self.device_id}")
    
    async def resume(self):
        """恢复任务（预留功能）"""
        if self.state_machine.current_state == WorkoutState.PAUSED:
            self.timer.resume()
            logger.info(f"▶️ 任务恢复: {self.device_id}")
    
    def get_progress_percentage(self) -> float:
        """
        获取完成百分比
        """
        if self.state_machine.target_count == 0:
            return 0
        return round(self.state_machine.current_count / self.state_machine.target_count * 100, 1)
    
    def get_remaining_time(self) -> int:
        """
        获取剩余时间（秒）
        """
        if self.state_machine.current_state != WorkoutState.COUNTING:
            return 0
        return max(0, self.state_machine.duration_limit - self.state_machine.get_elapsed_seconds())
    
    def get_workout_summary(self) -> Dict[str, Any]:
        """
        获取运动摘要
        """
        return {
            "device_id": self.device_id,
            "user_id": self.user_id,
            "state": self.state_machine.current_state.value,
            "current_count": self.state_machine.current_count,
            "target_count": self.state_machine.target_count,
            "progress": self.get_progress_percentage(),
            "elapsed": self.state_machine.get_elapsed_seconds(),
            "remaining_time": self.get_remaining_time(),
            "duration_limit": self.state_machine.duration_limit,
            "start_time": self.state_machine.start_time.isoformat() if self.state_machine.start_time else None,
            "end_time": self.state_machine.end_time.isoformat() if self.state_machine.end_time else None
        }
