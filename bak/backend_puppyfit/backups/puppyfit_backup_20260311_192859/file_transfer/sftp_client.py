"""
SFTP客户端 - 用于从终端拉取视频文件
"""
import paramiko
import os
import logging
from datetime import datetime
from typing import Optional, Dict, Any
import threading

logger = logging.getLogger(__name__)

class SFTPClient:
    """SFTP客户端类"""
    
    def __init__(self, host: str, port: int = 22, username: str = "ubt18", password: str = None):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.ssh_client = None
        self.sftp_client = None
        self.connected = False
        
    def connect(self) -> bool:
        """连接SFTP服务器"""
        try:
            self.ssh_client = paramiko.SSHClient()
            self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.ssh_client.connect(
                hostname=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                timeout=10
            )
            self.sftp_client = self.ssh_client.open_sftp()
            self.connected = True
            logger.info(f"✅ SFTP连接成功: {self.username}@{self.host}:{self.port}")
            return True
        except Exception as e:
            logger.error(f"❌ SFTP连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开SFTP连接"""
        try:
            if self.sftp_client:
                self.sftp_client.close()
            if self.ssh_client:
                self.ssh_client.close()
            self.connected = False
            logger.info("🔌 SFTP连接已断开")
        except Exception as e:
            logger.error(f"❌ 断开连接失败: {e}")
    
    def download_file(self, remote_path: str, local_path: str) -> bool:
        """下载文件"""
        try:
            # 确保本地目录存在
            local_dir = os.path.dirname(local_path)
            if local_dir and not os.path.exists(local_dir):
                os.makedirs(local_dir)
            
            self.sftp_client.get(remote_path, local_path)
            logger.info(f"📥 文件下载成功: {remote_path} -> {local_path}")
            return True
        except Exception as e:
            logger.error(f"❌ 文件下载失败: {e}")
            return False
    
    def upload_file(self, local_path: str, remote_path: str) -> bool:
        """上传文件"""
        try:
            self.sftp_client.put(local_path, remote_path)
            logger.info(f"📤 文件上传成功: {local_path} -> {remote_path}")
            return True
        except Exception as e:
            logger.error(f"❌ 文件上传失败: {e}")
            return False
    
    def list_files(self, remote_dir: str) -> list:
        """列出远程目录文件"""
        try:
            files = self.sftp_client.listdir(remote_dir)
            logger.info(f"📋 列出目录: {remote_dir}, 找到 {len(files)} 个文件")
            return files
        except Exception as e:
            logger.error(f"❌ 列出目录失败: {e}")
            return []
    
    def delete_file(self, remote_path: str) -> bool:
        """删除远程文件"""
        try:
            self.sftp_client.remove(remote_path)
            logger.info(f"🗑️ 文件删除成功: {remote_path}")
            return True
        except Exception as e:
            logger.error(f"❌ 文件删除失败: {e}")
            return False
    
    def get_file_info(self, remote_path: str) -> Optional[Dict[str, Any]]:
        """获取文件信息"""
        try:
            stat = self.sftp_client.stat(remote_path)
            return {
                "size": stat.st_size,
                "mtime": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "atime": datetime.fromtimestamp(stat.st_atime).isoformat()
            }
        except Exception as e:
            logger.error(f"❌ 获取文件信息失败: {e}")
            return None
