"""
WebSocket管理器 - 处理实时连接和消息推送
"""
import asyncio
import json
import logging
from typing import Dict, Set, Any
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

class ConnectionManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        # 活跃连接: {user_id: WebSocket}
        self.active_connections: Dict[str, WebSocket] = {}
        # 按班级分组的连接
        self.class_connections: Dict[str, Set[str]] = {}
        # 按设备分组的连接
        self.device_connections: Dict[str, Set[str]] = {}
        
    async def connect(self, websocket: WebSocket, user_id: str, class_name: str = None, device_id: str = None):
        """建立连接"""
        await websocket.accept()
        self.active_connections[user_id] = websocket
        
        # 按班级分组
        if class_name:
            if class_name not in self.class_connections:
                self.class_connections[class_name] = set()
            self.class_connections[class_name].add(user_id)
        
        # 按设备分组
        if device_id:
            if device_id not in self.device_connections:
                self.device_connections[device_id] = set()
            self.device_connections[device_id].add(user_id)
        
        logger.info(f"✅ WebSocket连接建立: user_id={user_id}, class={class_name}, device={device_id}")
        await self.send_personal_message(user_id, {
            "type": "connection_established",
            "message": "连接成功",
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def disconnect(self, user_id: str):
        """断开连接"""
        if user_id in self.active_connections:
            del self.active_connections[user_id]
        
        # 从班级分组中移除
        for class_name, users in self.class_connections.items():
            if user_id in users:
                users.remove(user_id)
                break
        
        # 从设备分组中移除
        for device_id, users in self.device_connections.items():
            if user_id in users:
                users.remove(user_id)
                break
        
        logger.info(f"🔌 WebSocket连接断开: user_id={user_id}")
    
    async def send_personal_message(self, user_id: str, message: dict):
        """发送私信给指定用户"""
        if user_id in self.active_connections:
            try:
                await self.active_connections[user_id].send_json(message)
                logger.debug(f"📤 私信发送成功: user_id={user_id}")
            except Exception as e:
                logger.error(f"❌ 私信发送失败: {e}")
    
    async def broadcast_to_class(self, class_name: str, message: dict):
        """广播给班级所有在线用户"""
        if class_name in self.class_connections:
            disconnected = []
            for user_id in self.class_connections[class_name]:
                try:
                    await self.send_personal_message(user_id, message)
                except Exception:
                    disconnected.append(user_id)
            
            # 清理断开连接的用户
            for user_id in disconnected:
                self.disconnect(user_id)
    
    async def broadcast_to_device(self, device_id: str, message: dict):
        """广播给关注指定设备的用户"""
        if device_id in self.device_connections:
            disconnected = []
            for user_id in self.device_connections[device_id]:
                try:
                    await self.send_personal_message(user_id, message)
                except Exception:
                    disconnected.append(user_id)
            
            for user_id in disconnected:
                self.disconnect(user_id)
    
    async def broadcast_all(self, message: dict):
        """广播给所有在线用户"""
        disconnected = []
        for user_id in self.active_connections:
            try:
                await self.send_personal_message(user_id, message)
            except Exception:
                disconnected.append(user_id)
        
        for user_id in disconnected:
            self.disconnect(user_id)
    
    def get_online_count(self) -> int:
        """获取在线用户数"""
        return len(self.active_connections)
    
    def get_class_online_count(self, class_name: str) -> int:
        """获取班级在线用户数"""
        return len(self.class_connections.get(class_name, set()))

# 创建全局连接管理器
manager = ConnectionManager()
