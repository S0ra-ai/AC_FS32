"""
实时推送服务 - 推送运动数据到前端
"""
import asyncio
import logging
from datetime import datetime
from typing import Optional

from .websocket_manager import manager

logger = logging.getLogger(__name__)

class RealtimePushService:
    """实时推送服务"""
    
    def __init__(self):
        self.running = False
        self.task = None
    
    async def start(self):
        """启动推送服务"""
        self.running = True
        self.task = asyncio.create_task(self._heartbeat_loop())
        logger.info("🚀 实时推送服务已启动")
    
    async def stop(self):
        """停止推送服务"""
        self.running = False
        if self.task:
            self.task.cancel()
        logger.info("🛑 实时推送服务已停止")
    
    async def _heartbeat_loop(self):
        """心跳循环，保持连接活跃"""
        while self.running:
            await asyncio.sleep(30)
            await manager.broadcast_all({
                "type": "heartbeat",
                "timestamp": datetime.utcnow().isoformat()
            })
    
    # ========== 运动数据推送 ==========
    
    async def push_count_update(self, device_id: str, user_id: str, count: int, target: int):
        """推送计数更新"""
        message = {
            "type": "count_update",
            "device_id": device_id,
            "user_id": user_id,
            "count": count,
            "target": target,
            "progress": f"{count}/{target}",
            "percentage": round(count / target * 100, 1) if target > 0 else 0,
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.broadcast_to_device(device_id, message)
        logger.debug(f"📊 推送计数更新: {device_id} -> {count}/{target}")
    
    async def push_state_change(self, device_id: str, user_id: str, old_state: str, new_state: str):
        """推送状态变化"""
        message = {
            "type": "state_change",
            "device_id": device_id,
            "user_id": user_id,
            "old_state": old_state,
            "new_state": new_state,
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.broadcast_to_device(device_id, message)
        logger.info(f"🔄 推送状态变化: {device_id} {old_state} -> {new_state}")
    
    async def push_workout_finished(self, device_id: str, user_id: str, final_count: int, target: int, reason: str):
        """推送任务完成"""
        message = {
            "type": "workout_finished",
            "device_id": device_id,
            "user_id": user_id,
            "final_count": final_count,
            "target": target,
            "reason": reason,
            "achieved": final_count >= target,
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.broadcast_to_device(device_id, message)
        logger.info(f"🏆 推送任务完成: {device_id} {final_count}/{target}")
    
    async def push_device_status(self, device_id: str, status: str, battery: int):
        """推送设备状态"""
        message = {
            "type": "device_status",
            "device_id": device_id,
            "status": status,
            "battery": battery,
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.broadcast_to_device(device_id, message)
        logger.debug(f"🔋 推送设备状态: {device_id} {status} {battery}%")
    
    async def push_alert(self, device_id: str, user_id: str, alert_type: str, message_text: str):
        """推送告警信息"""
        message = {
            "type": "alert",
            "device_id": device_id,
            "user_id": user_id,
            "alert_type": alert_type,
            "message": message_text,
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.broadcast_to_device(device_id, message)
        logger.warning(f"⚠️ 推送告警: {device_id} {alert_type} - {message_text}")

# 创建全局推送服务实例
push_service = RealtimePushService()
