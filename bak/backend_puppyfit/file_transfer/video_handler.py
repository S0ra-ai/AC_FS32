"""
视频处理器 - 处理终端上传的录像文件
"""
import os
import logging
import json
from datetime import datetime
from typing import Optional, Dict, Any
import threading
import queue

from .sftp_client import SFTPClient

logger = logging.getLogger(__name__)

class VideoHandler:
    """视频处理器类"""
    
    def __init__(self, base_dir: str = "./videos"):
        self.base_dir = base_dir
        self.task_queue = queue.Queue()
        self.processing = False
        self.worker_thread = None
        
        # 确保目录存在
        os.makedirs(base_dir, exist_ok=True)
        os.makedirs(f"{base_dir}/raw", exist_ok=True)
        os.makedirs(f"{base_dir}/processed", exist_ok=True)
        os.makedirs(f"{base_dir}/temp", exist_ok=True)
        
        logger.info(f"✅ 视频处理器初始化完成, 存储目录: {base_dir}")
    
    def start_worker(self):
        """启动工作线程"""
        self.processing = True
        self.worker_thread = threading.Thread(target=self._process_queue, daemon=True)
        self.worker_thread.start()
        logger.info("🚀 视频处理工作线程已启动")
    
    def stop_worker(self):
        """停止工作线程"""
        self.processing = False
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
        logger.info("🛑 视频处理工作线程已停止")
    
    def _process_queue(self):
        """处理队列中的任务"""
        while self.processing:
            try:
                task = self.task_queue.get(timeout=1)
                if task:
                    self._handle_video_task(task)
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"❌ 处理任务出错: {e}")
    
    def _handle_video_task(self, task: Dict[str, Any]):
        """处理单个视频任务"""
        try:
            task_id = task.get('task_id')
            device_id = task.get('device_id')
            file_name = task.get('file_name')
            remote_path = task.get('remote_path')
            sftp_config = task.get('sftp_config', {})
            
            logger.info(f"🎬 开始处理视频任务: task_id={task_id}, file={file_name}")
            
            # 1. 连接SFTP下载文件
            sftp = SFTPClient(
                host=sftp_config.get('host', '192.168.11.128'),
                port=sftp_config.get('port', 22),
                username=sftp_config.get('username', 'ubt18'),
                password=sftp_config.get('password')
            )
            
            if not sftp.connect():
                logger.error(f"❌ SFTP连接失败，无法下载视频")
                self._update_task_status(task_id, "failed", "SFTP连接失败")
                return
            
            # 2. 下载文件
            local_path = f"{self.base_dir}/raw/{file_name}"
            if not sftp.download_file(remote_path, local_path):
                logger.error(f"❌ 视频下载失败")
                self._update_task_status(task_id, "failed", "下载失败")
                sftp.disconnect()
                return
            
            logger.info(f"✅ 视频下载完成: {local_path}")
            
            # 3. 获取文件信息
            file_info = sftp.get_file_info(remote_path)
            sftp.disconnect()
            
            # 4. 解析文件名（格式：班级_姓名_个数.mp4）
            file_parts = file_name.replace('.mp4', '').split('_')
            class_name = file_parts[0] if len(file_parts) > 0 else "未知班级"
            student_name = file_parts[1] if len(file_parts) > 1 else "未知姓名"
            count = file_parts[2] if len(file_parts) > 2 else "0"
            
            # 5. 保存视频信息到数据库
            video_info = {
                "task_id": task_id,
                "device_id": device_id,
                "file_name": file_name,
                "local_path": local_path,
                "file_size": file_info.get('size') if file_info else 0,
                "class_name": class_name,
                "student_name": student_name,
                "count": count,
                "status": "completed",
                "created_at": datetime.utcnow().isoformat()
            }
            
            # 保存元数据
            meta_path = f"{self.base_dir}/processed/{file_name}.json"
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(video_info, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 视频处理完成: {file_name}")
            self._update_task_status(task_id, "completed", "处理成功", video_info)
            
        except Exception as e:
            logger.error(f"❌ 处理视频任务失败: {e}")
            self._update_task_status(task_id, "failed", str(e))
    
    def _update_task_status(self, task_id: str, status: str, message: str, data: Dict = None):
        """更新任务状态（可以通过WebSocket通知前端）"""
        logger.info(f"📊 任务状态更新: task_id={task_id}, status={status}, message={message}")
        # TODO: 可以通过WebSocket推送状态到前端
    
    def add_task(self, task: Dict[str, Any]):
        """添加视频处理任务"""
        self.task_queue.put(task)
        logger.info(f"📥 添加视频处理任务: {task.get('task_id')}")
        return {"success": True, "message": "任务已添加"}
    
    def get_video_list(self, class_name: Optional[str] = None) -> list:
        """获取视频列表"""
        videos = []
        processed_dir = f"{self.base_dir}/processed"
        
        if not os.path.exists(processed_dir):
            return videos
        
        for file in os.listdir(processed_dir):
            if file.endswith('.json'):
                with open(os.path.join(processed_dir, file), 'r', encoding='utf-8') as f:
                    video_info = json.load(f)
                    if class_name is None or video_info.get('class_name') == class_name:
                        videos.append(video_info)
        
        # 按时间倒序排序
        videos.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        return videos
    
    def get_video_info(self, file_name: str) -> Optional[Dict]:
        """获取单个视频信息"""
        meta_path = f"{self.base_dir}/processed/{file_name}.json"
        if os.path.exists(meta_path):
            with open(meta_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
