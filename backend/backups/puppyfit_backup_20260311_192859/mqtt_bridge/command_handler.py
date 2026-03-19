"""
极简MQTT命令处理器 - 只做最基本的事情
"""
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class MQTTCommandHandler:
    """极简命令处理器"""
    
    def __init__(self, mqtt_client):
        self.mqtt_client = mqtt_client
        self.device_id = None
        self.count = 0
        self.is_counting = False
        print("✅ 简化版命令处理器已创建")
        logger.info("简化版命令处理器已创建")
        
    async def handle_command(self, device_id: str, command: dict):
        """处理命令 - 只打印日志，不做复杂操作"""
        self.device_id = device_id
        cmd = command.get("cmd")
        print(f"📨 收到命令: {cmd}")
        logger.info(f"收到命令: {cmd}")
        
        if cmd == "start":
            self.is_counting = True
            self.count = 0
            print("🎯 开始计数")
        elif cmd == "stop":
            self.is_counting = False
            print("🛑 停止计数")
        elif cmd == "reset":
            self.count = 0
            print("🔄 重置计数")
        
        # 发送简单确认
        await self.mqtt_client.publish(
            f"puppy/control/{device_id}/ack",
            {
                "cmd": cmd,
                "status": "ack",
                "timestamp": datetime.utcnow().timestamp()
            }
        )
    
    async def handle_realtime_data(self, payload: dict):
        """处理实时数据"""
        if self.is_counting:
            self.count += 1
            print(f"📊 当前计数: {self.count}")
            logger.info(f"计数更新: {self.count}")
    
    async def handle_event(self, payload: dict):
        """处理事件"""
        print(f"🎤 语音事件: {payload.get('voice_text')}")
