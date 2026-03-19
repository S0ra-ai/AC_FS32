"""
WebSocket API - 实时监控接口
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Optional
import json
import logging

from monitor.websocket_manager import manager
from monitor.realtime_push import push_service

router = APIRouter()

logger = logging.getLogger(__name__)

@router.websocket("/ws/monitor/{user_id}")
async def websocket_monitor(
    websocket: WebSocket,
    user_id: str,
    class_name: Optional[str] = None,
    device_id: Optional[str] = None
):
    """
    WebSocket实时监控连接
    - user_id: 用户ID（教师/管理员）
    - class_name: 要监控的班级（可选）
    - device_id: 要监控的设备（可选）
    """
    logger.info(f"WebSocket连接请求: user_id={user_id}, class={class_name}, device={device_id}")
    
    try:
        await manager.connect(websocket, user_id, class_name, device_id)
        logger.info(f"✅ WebSocket连接建立: user_id={user_id}")
        
        # 发送当前在线人数
        await manager.send_personal_message(user_id, {
            "type": "online_count",
            "total": manager.get_online_count(),
            "class_online": manager.get_class_online_count(class_name) if class_name else 0
        })
        
        # 保持连接，接收客户端消息
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                logger.info(f"收到客户端消息: {message}")
                
                if message.get("type") == "ping":
                    await manager.send_personal_message(user_id, {
                        "type": "pong",
                        "timestamp": message.get("timestamp")
                    })
                    
            except json.JSONDecodeError:
                logger.warning(f"收到无效JSON: {data}")
            except Exception as e:
                logger.error(f"处理消息失败: {e}")
                
    except WebSocketDisconnect:
        manager.disconnect(user_id)
        logger.info(f"WebSocket断开: user_id={user_id}")
        
        # 通知其他用户有人离线
        await manager.broadcast_all({
            "type": "user_offline",
            "user_id": user_id,
            "online_count": manager.get_online_count()
        })
    except Exception as e:
        logger.error(f"WebSocket错误: {e}")
        manager.disconnect(user_id)
