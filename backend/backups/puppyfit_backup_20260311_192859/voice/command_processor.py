"""
语音命令处理器 - 支持录像触发
"""
import logging
import json
from datetime import datetime
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class CommandProcessor:
    """命令处理器 - 支持录像触发"""
    
    def __init__(self):
        self.commands = {
            "greet": ["你好", "hello", "嗨", "hi", "打个招呼"],
            "encourage": ["加油", "鼓励", "真棒", "鼓励一下", "鼓励我一下"],
            "start": ["开始", "开始训练", "开始运动", "start"],
            "stop": ["停止", "结束", "stop", "停下"],
            "record": ["录像", "开始录像", "拍摄", "record", "录制"],
            "stop_record": ["停止录像", "结束录像", "stop record"],
            "query": ["成绩", "分数", "多少分", "查询"],
            "history": ["历史", "记录", "之前", "history"],
            "music": ["音乐", "放歌", "唱歌"],
            "pause": ["暂停", "pause"],
            "resume": ["继续", "resume"]
        }
        
        self.responses = {
            "greet": "你好呀！我是你的运动小助手！",
            "encourage": "加油！你做得很好！坚持就是胜利！",
            "start": "好的，开始训练！我会为你计数！",
            "stop": "训练已停止，你真棒！",
            "record": "好的，开始录像！",
            "stop_record": "录像已停止",
            "query": "让我看看你的成绩...",
            "history": "正在查询你的历史成绩...",
            "music": "正在为你播放音乐",
            "pause": "已暂停",
            "resume": "继续训练"
        }
        
        self.command_names = {
            "greet": "打招呼",
            "encourage": "鼓励",
            "start": "开始训练",
            "stop": "停止训练",
            "record": "开始录像",
            "stop_record": "停止录像",
            "query": "查询成绩",
            "history": "历史成绩",
            "music": "播放音乐",
            "pause": "暂停",
            "resume": "继续"
        }
    
    def process(self, text: str, user_id: str = None, user_name: str = None) -> dict:
        """处理语音命令"""
        if not text:
            return {
                "success": False,
                "command": "unknown",
                "message": "未收到语音输入",
                "response_text": "请再说一遍"
            }
        
        text_lower = text.lower().strip()
        logger.info(f"处理命令: {text}, 用户: {user_name}({user_id})")
        
        # 关键词匹配
        for cmd, keywords in self.commands.items():
            for keyword in keywords:
                if keyword in text_lower or keyword in text:
                    logger.info(f"匹配到命令: {cmd}, 关键词: {keyword}")
                    
                    result = {
                        "success": True,
                        "command": cmd,
                        "command_name": self.command_names.get(cmd, cmd),
                        "message": self.responses.get(cmd, "收到指令"),
                        "response_text": self.responses.get(cmd, "好的"),
                        "user_id": user_id,
                        "user_name": user_name,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    # 如果是录像命令，添加特殊标记
                    if cmd == "record":
                        video_name = f"record_{user_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                        result["action"] = "start_recording"
                        result["video_name"] = video_name
                        result["video_path"] = f"/home/ubuntu/static/videos/{video_name}.mp4"
                    elif cmd == "stop_record":
                        result["action"] = "stop_recording"
                    elif cmd == "query":
                        result["action"] = "query_score"
                    elif cmd == "history":
                        result["action"] = "query_history"
                    
                    return result
        
        # 没有匹配的命令
        logger.warning(f"未识别的命令: {text}")
        return {
            "success": False,
            "command": "unknown",
            "message": "未识别的命令",
            "response_text": "抱歉，我没听懂你说什么",
            "user_id": user_id,
            "user_name": user_name,
            "timestamp": datetime.now().isoformat()
        }

# 创建全局实例
command_processor = CommandProcessor()
