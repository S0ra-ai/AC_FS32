"""
监控WebSocket - 接收终端摄像头数据，实时处理仰卧起坐计数
使用独立路径 /ws/camera/ 避免与其他WebSocket冲突
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, Set
import sqlite3

logger = logging.getLogger(__name__)

router = APIRouter()

class ConnectionManager:
    """WebSocket连接管理器"""
    def __init__(self):
        # 设备ID -> WebSocket映射
        self.active_connections: Dict[str, WebSocket] = {}
        # 设备ID -> 当前计数
        self.counts: Dict[str, int] = {}
        # 设备ID -> 最后活动时间
        self.last_seen: Dict[str, str] = {}
    
    async def connect(self, device_id: str, websocket: WebSocket):
        """新设备连接"""
        await websocket.accept()
        self.active_connections[device_id] = websocket
        self.counts[device_id] = 0
        self.last_seen[device_id] = datetime.now().isoformat()
        print(f"🔍 [DEBUG] 设备 {device_id} 连接成功，当前连接数: {len(self.active_connections)}")
        logger.info(f"✅ 设备 {device_id} 连接成功，当前连接数: {len(self.active_connections)}")
        
        # 发送欢迎消息
        await websocket.send_json({
            "type": "connection_established",
            "device_id": device_id,
            "message": "连接成功，开始传输数据",
            "timestamp": datetime.now().isoformat()
        })
        print(f"🔍 [DEBUG] 已发送欢迎消息给 {device_id}")
    
    def disconnect(self, device_id: str):
        """设备断开"""
        if device_id in self.active_connections:
            del self.active_connections[device_id]
        if device_id in self.counts:
            del self.counts[device_id]
        if device_id in self.last_seen:
            del self.last_seen[device_id]
        print(f"🔍 [DEBUG] 设备 {device_id} 断开，剩余连接: {len(self.active_connections)}")
        logger.info(f"❌ 设备 {device_id} 断开，剩余连接: {len(self.active_connections)}")
    
    async def send_to_device(self, device_id: str, message: dict):
        """向指定设备发送消息"""
        if device_id in self.active_connections:
            try:
                await self.active_connections[device_id].send_json(message)
                print(f"🔍 [DEBUG] 发送消息到 {device_id}: {message.get('type')}")
                logger.info(f"📤 发送消息到 {device_id}: {message.get('type')}")
                return True
            except Exception as e:
                print(f"🔍 [DEBUG] 发送消息到 {device_id} 失败: {e}")
                logger.error(f"❌ 发送消息到 {device_id} 失败: {e}")
                self.disconnect(device_id)
                return False
        else:
            print(f"🔍 [DEBUG] 设备 {device_id} 不在线")
            logger.warning(f"⚠️ 设备 {device_id} 不在线")
            return False
    
    def get_count(self, device_id: str) -> int:
        """获取当前计数"""
        return self.counts.get(device_id, 0)
    
    def set_count(self, device_id: str, count: int):
        """设置计数"""
        self.counts[device_id] = count
        self.last_seen[device_id] = datetime.now().isoformat()
        print(f"🔍 [DEBUG] 设备 {device_id} 计数更新: {count}")
        logger.info(f"📊 设备 {device_id} 计数更新: {count}")
    
    def increment_count(self, device_id: str) -> int:
        """增加计数"""
        if device_id in self.counts:
            self.counts[device_id] += 1
        else:
            self.counts[device_id] = 1
        self.last_seen[device_id] = datetime.now().isoformat()
        return self.counts[device_id]
    
    def get_active_devices(self) -> list:
        """获取所有在线设备"""
        return [
            {
                "device_id": dev_id,
                "count": self.counts.get(dev_id, 0),
                "last_seen": self.last_seen.get(dev_id, "")
            }
            for dev_id in self.active_connections.keys()
        ]

# 创建全局管理器
manager = ConnectionManager()

# 使用独立路径 /ws/camera/ 避免与其他WebSocket冲突
@router.websocket("/ws/camera/{device_id}")
async def monitor_websocket(websocket: WebSocket, device_id: str):
    """监控WebSocket - 接收摄像头数据（独立路径）"""
    print(f"\n🔍 [DEBUG] ===== 新摄像头WebSocket连接请求: {device_id} =====")
    
    # 连接
    await manager.connect(device_id, websocket)
    print(f"🔍 [DEBUG] 设备 {device_id} 连接完成")
    
    try:
        while True:
            # 接收终端消息
            print(f"🔍 [DEBUG] 等待接收 {device_id} 的消息...")
            message = await websocket.receive_text()
            print(f"🔍 [DEBUG] 收到原始消息: {message}")
            
            data = json.loads(message)
            print(f"🔍 [DEBUG] 解析后的数据: {data}")
            
            logger.info(f"📥 收到设备 {device_id} 数据: {data.get('type', 'unknown')}")
            
            # 处理不同类型的消息
            msg_type = data.get("type", "unknown")
            print(f"🔍 [DEBUG] 消息类型: {msg_type}")
            
            if msg_type == "frame":
                print(f"🔍 [DEBUG] 进入 frame 处理分支")
                await handle_frame(device_id, data, websocket)
                print(f"🔍 [DEBUG] frame 处理完成")
                
            elif msg_type == "count":
                print(f"🔍 [DEBUG] 进入 count 处理分支")
                await handle_count(device_id, data, websocket)
                print(f"🔍 [DEBUG] count 处理完成")
                
            elif msg_type == "pose":
                print(f"🔍 [DEBUG] 进入 pose 处理分支")
                await handle_pose(device_id, data, websocket)
                print(f"🔍 [DEBUG] pose 处理完成")
                
            elif msg_type == "heartbeat":
                print(f"🔍 [DEBUG] 进入 heartbeat 处理分支")
                await handle_heartbeat(device_id, websocket)
                print(f"🔍 [DEBUG] heartbeat 处理完成")
                
            else:
                print(f"🔍 [DEBUG] 未知消息类型: {msg_type}")
                logger.warning(f"⚠️ 未知消息类型: {msg_type}")
                await websocket.send_json({
                    "type": "error",
                    "message": f"未知消息类型: {msg_type}",
                    "timestamp": datetime.now().isoformat()
                })
                
    except WebSocketDisconnect:
        print(f"🔍 [DEBUG] 设备 {device_id} WebSocket断开")
        manager.disconnect(device_id)
        logger.info(f"🔌 设备 {device_id} WebSocket断开")
    except json.JSONDecodeError as e:
        print(f"🔍 [DEBUG] JSON解析失败: {e}, 原始消息: {message}")
        logger.error(f"❌ JSON解析失败: {e}, 原始消息: {message}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": "JSON格式错误",
                "timestamp": datetime.now().isoformat()
            })
        except:
            pass
        manager.disconnect(device_id)
    except Exception as e:
        print(f"🔍 [DEBUG] WebSocket错误 {device_id}: {e}")
        logger.error(f"❌ WebSocket错误 {device_id}: {e}")
        import traceback
        traceback.print_exc()
        manager.disconnect(device_id)

async def handle_frame(device_id: str, data: dict, websocket: WebSocket):
    """处理摄像头帧"""
    print(f"\n🔍 [DEBUG] ===== handle_frame 开始 =====")
    print(f"🔍 [DEBUG] device_id: {device_id}")
    print(f"🔍 [DEBUG] data: {data}")
    
    try:
        logger.info(f"🖼️ 处理帧数据，设备 {device_id}")
        
        # 获取计数（如果终端传了的话）
        count = data.get("count", manager.get_count(device_id))
        print(f"🔍 [DEBUG] 获取到的计数: {count}")
        
        # 如果有新的计数，更新
        if "count" in data:
            manager.set_count(device_id, data["count"])
            count = data["count"]
            print(f"🔍 [DEBUG] 更新计数为: {count}")
            logger.info(f"📊 更新计数: {count}")
        
        # 保存到数据库
        try:
            await save_to_database(device_id, count)
            print(f"🔍 [DEBUG] 数据库保存成功")
        except Exception as db_err:
            print(f"🔍 [DEBUG] 数据库保存失败: {db_err}")
            logger.error(f"💾 数据库保存失败: {db_err}")
        
        # 返回确认
        response = {
            "type": "frame_ack",
            "device_id": device_id,
            "count": count,
            "message": f"收到第 {count} 次",
            "timestamp": datetime.now().isoformat()
        }
        
        print(f"🔍 [DEBUG] 准备发送响应: {response}")
        logger.info(f"📤 发送帧确认: count={count}")
        
        await websocket.send_json(response)
        print(f"🔍 [DEBUG] 响应发送完成")
        
    except Exception as e:
        print(f"🔍 [DEBUG] handle_frame 异常: {e}")
        logger.error(f"❌ 处理帧失败: {e}")
        import traceback
        traceback.print_exc()
        try:
            await websocket.send_json({
                "type": "error",
                "message": f"处理帧失败: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })
        except:
            pass
    
    print(f"🔍 [DEBUG] ===== handle_frame 结束 =====\n")

async def handle_count(device_id: str, data: dict, websocket: WebSocket):
    """处理计数数据"""
    print(f"\n🔍 [DEBUG] ===== handle_count 开始 =====")
    try:
        count = data.get("count", 0)
        manager.set_count(device_id, count)
        print(f"🔍 [DEBUG] 设备 {device_id} 收到计数: {count}")
        logger.info(f"🔢 设备 {device_id} 收到计数: {count}")
        
        # 保存到数据库
        await save_to_database(device_id, count)
        
        # 返回确认
        response = {
            "type": "count_ack",
            "device_id": device_id,
            "count": count,
            "message": f"当前计数: {count}",
            "timestamp": datetime.now().isoformat()
        }
        print(f"🔍 [DEBUG] 发送计数确认: {response}")
        await websocket.send_json(response)
        
    except Exception as e:
        print(f"🔍 [DEBUG] handle_count 异常: {e}")
        logger.error(f"❌ 处理计数失败: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
                "timestamp": datetime.now().isoformat()
            })
        except:
            pass
    print(f"🔍 [DEBUG] ===== handle_count 结束 =====\n")

async def handle_pose(device_id: str, data: dict, websocket: WebSocket):
    """处理姿态数据"""
    print(f"\n🔍 [DEBUG] ===== handle_pose 开始 =====")
    try:
        pose = data.get("pose", {})
        count = pose.get("count", manager.get_count(device_id))
        state = pose.get("state", "unknown")
        
        manager.set_count(device_id, count)
        print(f"🔍 [DEBUG] 设备 {device_id} 姿态: {state}, 计数: {count}")
        logger.info(f"🧍 设备 {device_id} 姿态: {state}, 计数: {count}")
        
        # 保存到数据库
        await save_to_database(device_id, count, state)
        
        # 返回确认
        response = {
            "type": "pose_ack",
            "device_id": device_id,
            "count": count,
            "state": state,
            "timestamp": datetime.now().isoformat()
        }
        print(f"🔍 [DEBUG] 发送姿态确认: {response}")
        await websocket.send_json(response)
        
    except Exception as e:
        print(f"🔍 [DEBUG] handle_pose 异常: {e}")
        logger.error(f"❌ 处理姿态失败: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
                "timestamp": datetime.now().isoformat()
            })
        except:
            pass
    print(f"🔍 [DEBUG] ===== handle_pose 结束 =====\n")

async def handle_heartbeat(device_id: str, websocket: WebSocket):
    """处理心跳"""
    print(f"\n🔍 [DEBUG] ===== handle_heartbeat 开始 =====")
    try:
        print(f"🔍 [DEBUG] 设备 {device_id} 心跳")
        logger.info(f"💓 设备 {device_id} 心跳")
        await websocket.send_json({
            "type": "heartbeat_ack",
            "device_id": device_id,
            "timestamp": datetime.now().isoformat()
        })
        print(f"🔍 [DEBUG] 心跳响应发送完成")
    except Exception as e:
        print(f"🔍 [DEBUG] handle_heartbeat 异常: {e}")
        logger.error(f"❌ 心跳响应失败: {e}")
    print(f"🔍 [DEBUG] ===== handle_heartbeat 结束 =====\n")

async def save_to_database(device_id: str, count: int, state: str = None):
    """保存数据到数据库"""
    try:
        conn = sqlite3.connect('workout_records.db')
        cursor = conn.cursor()
        
        # 确保表存在
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS monitor_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT,
                count INTEGER,
                state TEXT,
                created_at TIMESTAMP
            )
        """)
        
        cursor.execute("""
            INSERT INTO monitor_data (device_id, count, state, created_at)
            VALUES (?, ?, ?, ?)
        """, (device_id, count, state, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
        print(f"🔍 [DEBUG] 已保存计数 {count} 到数据库，设备 {device_id}")
        logger.debug(f"💾 已保存计数 {count} 到数据库，设备 {device_id}")
        
    except Exception as e:
        print(f"🔍 [DEBUG] 保存数据失败: {e}")
        logger.error(f"❌ 保存数据失败: {e}")
        raise

# ========== HTTP接口（供前端查询）==========

@router.get("/api/monitor/status/{device_id}")
async def get_device_status(device_id: str):
    """获取设备状态"""
    from utils.response import success
    
    return success(data={
        "device_id": device_id,
        "online": device_id in manager.active_connections,
        "count": manager.get_count(device_id),
        "last_seen": manager.last_seen.get(device_id, "")
    })

@router.get("/api/monitor/devices")
async def get_all_devices():
    """获取所有在线设备"""
    from utils.response import success
    
    devices = manager.get_active_devices()
    return success(data={
        "total": len(devices),
        "devices": devices
    })

@router.get("/api/monitor/history/{device_id}")
async def get_device_history(device_id: str, limit: int = 100):
    """获取设备历史数据"""
    from utils.response import success
    
    try:
        conn = sqlite3.connect('workout_records.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT count, state, created_at FROM monitor_data
            WHERE device_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (device_id, limit))
        
        rows = cursor.fetchall()
        history = [
            {
                "count": row[0],
                "state": row[1],
                "time": row[2]
            }
            for row in rows
        ]
        
        conn.close()
        return success(data={
            "device_id": device_id,
            "total": len(history),
            "history": history
        })
        
    except Exception as e:
        logger.error(f"❌ 查询历史失败: {e}")
        return success(data={"device_id": device_id, "history": []})
