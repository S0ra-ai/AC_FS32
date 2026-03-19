"""
WebSocket接口 - 完全同步版本
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import json
import logging
from typing import Dict, Set
from datetime import datetime

logger = logging.getLogger(__name__)

router = APIRouter()

class ConnectionManager:
    """WebSocket连接管理器"""
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.user_connections: Dict[str, Set[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: str, class_name: str = None, device_id: str = None):
        """新连接"""
        await websocket.accept()
        self.active_connections[user_id] = websocket
        
        if user_id not in self.user_connections:
            self.user_connections[user_id] = set()
        self.user_connections[user_id].add(websocket)
        
        logger.info(f"WebSocket连接: {user_id}")
        
        # 发送欢迎消息
        await websocket.send_json({
            "type": "connection_established",
            "user_id": user_id,
            "timestamp": datetime.now().isoformat()
        })
    
    def disconnect(self, websocket: WebSocket, user_id: str):
        """断开连接"""
        if user_id in self.active_connections:
            del self.active_connections[user_id]
        
        if user_id in self.user_connections:
            self.user_connections[user_id].discard(websocket)
            if not self.user_connections[user_id]:
                del self.user_connections[user_id]
        
        logger.info(f"WebSocket断开: {user_id}")
    
    async def send_personal_message(self, message: dict, user_id: str):
        """发送个人消息"""
        if user_id in self.active_connections:
            try:
                await self.active_connections[user_id].send_json(message)
            except Exception as e:
                logger.error(f"发送消息失败: {e}")
    
    async def broadcast(self, message: dict):
        """广播消息"""
        for user_id, websocket in self.active_connections.items():
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"广播消息失败: {user_id}, {e}")

# 创建全局管理器
manager = ConnectionManager()

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket主端点"""
    user_id = None
    try:
        # 等待第一条消息，包含用户信息
        data = await websocket.receive_text()
        message = json.loads(data)
        
        user_id = message.get("user_id")
        class_name = message.get("class_name")
        device_id = message.get("device_id")
        
        if not user_id:
            await websocket.close(code=1008, reason="Missing user_id")
            return
        
        await manager.connect(websocket, user_id, class_name, device_id)
        
        while True:
            # 接收消息
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # 处理心跳
            if message.get("type") == "heartbeat":
                await websocket.send_json({
                    "type": "heartbeat_ack",
                    "timestamp": datetime.now().isoformat()
                })
            
            # 处理其他消息
            elif message.get("type") == "message":
                # 转发消息
                target_user = message.get("target_user")
                if target_user:
                    await manager.send_personal_message({
                        "type": "message",
                        "from": user_id,
                        "content": message.get("content"),
                        "timestamp": datetime.now().isoformat()
                    }, target_user)
            
            elif message.get("type") == "broadcast":
                # 广播消息
                await manager.broadcast({
                    "type": "broadcast",
                    "from": user_id,
                    "content": message.get("content"),
                    "timestamp": datetime.now().isoformat()
                })
    
    except WebSocketDisconnect:
        if user_id:
            manager.disconnect(websocket, user_id)
    except Exception as e:
        logger.error(f"WebSocket错误: {e}")
        if user_id:
            manager.disconnect(websocket, user_id)

@router.websocket("/ws/echo")
async def websocket_echo(websocket: WebSocket):
    """回声测试WebSocket"""
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            await websocket.send_text(f"Echo: {data}")
    except WebSocketDisconnect:
        pass

@router.websocket("/ws/monitor/{user_id}")
async def websocket_monitor(websocket: WebSocket, user_id: str):
    """监控专用WebSocket"""
    await websocket.accept()
    logger.info(f"监控连接: {user_id}")
    
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            # 这里可以处理监控数据
            await websocket.send_json({
                "type": "ack",
                "received": message,
                "timestamp": datetime.now().isoformat()
            })
    
    except WebSocketDisconnect:
        logger.info(f"监控断开: {user_id}")
    except Exception as e:
        logger.error(f"监控错误: {e}")
