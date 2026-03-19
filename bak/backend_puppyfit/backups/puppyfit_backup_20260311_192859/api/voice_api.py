"""
语音接口 - 支持录像触发
"""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from typing import Optional
import logging
import sqlite3
from datetime import datetime

from utils.response import success, server_error
from utils.auth import get_current_user
from voice.command_processor import command_processor
from voice.tts_service import tts_service
from mqtt_bridge import mqtt_client
from service.recording_service import recording_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice", tags=["语音"])

class VoiceCommandRequest(BaseModel):
    text: str
    device_id: Optional[str] = None

class VoiceTestRequest(BaseModel):
    text: str

@router.post("/command")
async def voice_command(
    request: VoiceCommandRequest,
    current_user: dict = Depends(get_current_user)
):
    """处理语音命令 - 支持录像触发"""
    try:
        user_id = current_user.get("user_id")
        user_name = current_user.get("name", "用户")
        
        logger.info(f"收到语音命令: {request.text}, 用户: {user_name}({user_id})")
        
        # 处理命令
        result = command_processor.process(request.text, user_id, user_name)
        
        # 如果需要语音播报
        if result["success"]:
            tts_service.speak(result["response_text"])
            
            # 如果是录像命令，通过MQTT下发到设备
            if result.get("action") in ["start_recording", "stop_recording"]:
                device_id = request.device_id or "puppy_001"
                
                # 构建录像指令
                command = {
                    "cmd": "record" if result["action"] == "start_recording" else "stop_record",
                    "user_id": user_id,
                    "user_name": user_name,
                    "timestamp": result["timestamp"],
                    "video_name": result.get("video_name") if result["action"] == "start_recording" else None
                }
                
                # 通过MQTT发送
                mqtt_client.send_command(device_id, command)
                
                # 记录录像任务
                if result["action"] == "start_recording":
                    recording_service.start_recording(
                        user_id=user_id,
                        device_id=device_id,
                        video_name=result.get("video_name"),
                        command=command
                    )
                
                logger.info(f"已下发录像指令到设备 {device_id}: {command}")
            
            # 如果是查询成绩命令
            elif result.get("action") == "query_score":
                # 查询最新成绩
                conn = sqlite3.connect('workout_records.db')
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT final_count, created_at FROM workout_records 
                    WHERE user_id = ? ORDER BY created_at DESC LIMIT 1
                """, (user_id,))
                row = cursor.fetchone()
                conn.close()
                
                if row:
                    score = row[0]
                    date = row[1][:10]
                    result["score_data"] = {
                        "score": score,
                        "date": date
                    }
                    result["response_text"] = f"你最近一次成绩是{score}个，是在{date}完成的"
                else:
                    result["response_text"] = "你还没有运动记录，快开始训练吧！"
            
            # 如果是查询历史命令
            elif result.get("action") == "query_history":
                # 查询历史成绩
                conn = sqlite3.connect('workout_records.db')
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT final_count, created_at FROM workout_records 
                    WHERE user_id = ? ORDER BY created_at DESC LIMIT 5
                """, (user_id,))
                rows = cursor.fetchall()
                conn.close()
                
                if rows:
                    history = []
                    for row in rows:
                        history.append({
                            "score": row[0],
                            "date": row[1][:10]
                        })
                    result["history"] = history
                    
                    # 生成播报文本
                    scores_text = "、".join([f"{h['date']} {h['score']}个" for h in history])
                    result["response_text"] = f"你最近5次成绩分别是：{scores_text}"
                else:
                    result["response_text"] = "你还没有运动记录"
        
        return success(data={
            "command": result.get("command_name", result["command"]),
            "message": result["message"],
            "response_text": result["response_text"],
            "success": result["success"],
            "action": result.get("action"),
            "video_name": result.get("video_name"),
            "score_data": result.get("score_data"),
            "history": result.get("history")
        })
        
    except Exception as e:
        logger.error(f"语音命令处理失败: {e}")
        return server_error(message=str(e))

@router.post("/test")
async def voice_test(request: VoiceTestRequest):
    """测试语音接口"""
    try:
        logger.info(f"收到语音测试: {request.text}")
        return success(data={
            "received": request.text,
            "echo": f"收到: {request.text}"
        })
    except Exception as e:
        logger.error(f"语音测试失败: {e}")
        return server_error(message=str(e))

@router.get("/commands")
async def get_commands():
    """获取支持的命令列表"""
    return success(data={
        "commands": [
            "打个招呼",
            "鼓励我一下",
            "开始训练",
            "停止训练",
            "开始录像",
            "停止录像",
            "查询成绩",
            "历史成绩",
            "播放音乐",
            "暂停",
            "继续"
        ]
    })
