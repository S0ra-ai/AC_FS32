"""
文件传输服务 - 处理终端上传的视频文件
使用SFTP协议拉取文件
"""
import os
import paramiko
import sqlite3
import logging
import threading
import time
from datetime import datetime
from typing import Optional, Dict, List
import hashlib
import json

# 从config导入配置
from config import settings, SFTP_CONFIG, FILE_TRANSFER_CONFIG, VIDEO_CONFIG

logger = logging.getLogger(__name__)

class FileTransferService:
    """文件传输服务"""
    
    def __init__(self):
        self.sftp_config = SFTP_CONFIG
        self.config = FILE_TRANSFER_CONFIG
        self.video_config = VIDEO_CONFIG
        self.pending_tasks: Dict[str, dict] = {}
        self._init_db()
        self._start_worker()
        logger.info(f"✅ 文件传输服务初始化完成 - 本地存储: {self.sftp_config['local_path']}")
    
    def _init_db(self):
        """初始化数据库表"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 文件传输记录表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS file_transfers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transfer_id TEXT UNIQUE,
                    task_id TEXT,
                    device_id TEXT,
                    file_name TEXT,
                    file_size INTEGER,
                    checksum TEXT,
                    remote_path TEXT,
                    local_path TEXT,
                    status TEXT DEFAULT 'pending',
                    retry_count INTEGER DEFAULT 0,
                    error_msg TEXT,
                    created_at TIMESTAMP,
                    completed_at TIMESTAMP
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_transfers_status ON file_transfers(status)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_transfers_task ON file_transfers(task_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_transfers_device ON file_transfers(device_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_transfers_created ON file_transfers(created_at)")
            
            conn.commit()
            conn.close()
            logger.info("✅ 文件传输表初始化成功")
        except Exception as e:
            logger.error(f"❌ 文件传输表初始化失败: {e}")
    
    def _start_worker(self):
        """启动后台工作线程"""
        def worker():
            logger.info(f"🚀 文件传输工作线程已启动 (间隔: {self.config['worker_interval']}秒)")
            while True:
                try:
                    self._process_pending_tasks()
                except Exception as e:
                    logger.error(f"工作线程错误: {e}")
                time.sleep(self.config["worker_interval"])
        
        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
    
    def _process_pending_tasks(self):
        """处理待下载的任务"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 查询待处理的任务
            cursor.execute("""
                SELECT * FROM file_transfers 
                WHERE status = 'pending' AND retry_count < ?
                ORDER BY created_at ASC
                LIMIT ?
            """, (self.config["max_retry"], self.config["max_concurrent"]))
            
            # 获取列名
            columns = [description[0] for description in cursor.description]
            rows = cursor.fetchall()
            conn.close()
            
            for row in rows:
                transfer = dict(zip(columns, row))
                transfer_id = transfer['transfer_id']
                
                # 检查文件格式是否允许
                file_ext = os.path.splitext(transfer['file_name'])[1].lower()
                if file_ext not in self.config["allowed_extensions"]:
                    logger.warning(f"⚠️ 不支持的文件格式: {file_ext}，跳过下载")
                    self._update_transfer_status(transfer_id, 'failed', '不支持的文件格式')
                    continue
                
                # 检查文件大小
                if transfer['file_size'] > self.config["max_file_size"]:
                    logger.warning(f"⚠️ 文件过大: {transfer['file_size']} > {self.config['max_file_size']}，跳过下载")
                    self._update_transfer_status(transfer_id, 'failed', '文件过大')
                    continue
                
                # 启动下载线程
                thread = threading.Thread(
                    target=self._download_file,
                    args=(transfer_id,),
                    daemon=True
                )
                thread.start()
                logger.info(f"📥 启动下载任务: {transfer_id} - {transfer['file_name']}")
                
                # 避免同时启动太多线程
                time.sleep(0.5)
                
        except Exception as e:
            logger.error(f"处理待处理任务失败: {e}")
    
    def _update_transfer_status(self, transfer_id: str, status: str, error_msg: str = None):
        """更新传输状态"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            if status == 'completed':
                cursor.execute("""
                    UPDATE file_transfers 
                    SET status = ?, completed_at = ? 
                    WHERE transfer_id = ?
                """, (status, datetime.now().isoformat(), transfer_id))
                logger.info(f"✅ 传输完成: {transfer_id}")
            elif error_msg:
                cursor.execute("""
                    UPDATE file_transfers 
                    SET status = ?, retry_count = retry_count + 1, error_msg = ? 
                    WHERE transfer_id = ?
                """, (status, error_msg, transfer_id))
                logger.warning(f"⚠️ 传输失败: {transfer_id} - {error_msg}")
            else:
                cursor.execute("""
                    UPDATE file_transfers 
                    SET status = ? 
                    WHERE transfer_id = ?
                """, (status, transfer_id))
                logger.info(f"📝 传输状态更新: {transfer_id} -> {status}")
            
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"更新传输状态失败: {e}")
    
    def _download_file(self, transfer_id: str):
        """下载文件"""
        conn = None
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 获取任务信息
            cursor.execute("SELECT * FROM file_transfers WHERE transfer_id = ?", (transfer_id,))
            columns = [description[0] for description in cursor.description]
            row = cursor.fetchone()
            
            if not row:
                logger.error(f"传输任务不存在: {transfer_id}")
                return
            
            transfer = dict(zip(columns, row))
            
            # 更新状态为下载中
            self._update_transfer_status(transfer_id, 'downloading')
            conn.close()
            conn = None
            
            local_file = None
            try:
                logger.info(f"📥 开始下载: {transfer['file_name']} (大小: {transfer['file_size']} bytes)")
                
                # 连接SFTP
                transport = paramiko.Transport((self.sftp_config["host"], self.sftp_config["port"]))
                transport.connect(
                    username=self.sftp_config["username"],
                    password=self.sftp_config["password"]
                )
                sftp = paramiko.SFTPClient.from_transport(transport)
                
                # 远程文件路径
                remote_file = os.path.join(
                    self.sftp_config["remote_path"],
                    transfer['file_name']
                )
                
                # 本地文件路径
                local_dir = self.sftp_config["local_path"]
                local_file = os.path.join(local_dir, transfer['file_name'])
                
                # 确保本地目录存在
                os.makedirs(local_dir, exist_ok=True)
                
                # 下载文件
                logger.info(f"⬇️ 下载中: {remote_file} -> {local_file}")
                sftp.get(remote_file, local_file)
                
                # 验证文件大小
                file_size = os.path.getsize(local_file)
                if file_size != transfer['file_size']:
                    raise Exception(
                        f"文件大小不匹配: 期望 {transfer['file_size']}, 实际 {file_size}"
                    )
                
                # 计算MD5验证
                md5_hash = hashlib.md5()
                with open(local_file, "rb") as f:
                    for chunk in iter(lambda: f.read(self.config["chunk_size"]), b""):
                        md5_hash.update(chunk)
                file_md5 = md5_hash.hexdigest()
                
                if file_md5 != transfer['checksum']:
                    raise Exception(
                        f"MD5不匹配: 期望 {transfer['checksum']}, 实际 {file_md5}"
                    )
                
                # 更新数据库
                self._update_transfer_status(transfer_id, 'completed')
                
                logger.info(f"✅ 文件下载完成: {transfer['file_name']} ({file_size} bytes)")
                
                # 关联到视频表
                self._link_to_video(transfer, local_file)
                
                # 关闭SFTP连接
                sftp.close()
                transport.close()
                
            except Exception as e:
                logger.error(f"❌ 文件下载失败: {transfer_id}, 错误: {e}")
                
                # 更新重试状态
                retry_count = transfer['retry_count'] + 1
                if retry_count >= self.config["max_retry"]:
                    self._update_transfer_status(transfer_id, 'failed', str(e))
                    logger.error(f"❌ 下载任务失败已达最大重试次数: {transfer_id}")
                else:
                    self._update_transfer_status(transfer_id, 'pending', str(e))
                    logger.info(f"🔄 下载任务将重试 ({retry_count}/{self.config['max_retry']}): {transfer_id}")
                
                # 删除可能不完整的本地文件
                if local_file and os.path.exists(local_file):
                    try:
                        os.remove(local_file)
                        logger.info(f"🗑️ 已删除不完整文件: {local_file}")
                    except Exception as rm_err:
                        logger.error(f"删除不完整文件失败: {rm_err}")
                
        except Exception as e:
            logger.error(f"下载过程异常: {e}")
        finally:
            if conn:
                conn.close()
    
    def _link_to_video(self, transfer: dict, local_file: str):
        """关联到视频表"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 检查是否已存在视频记录
            cursor.execute("""
                SELECT id FROM videos 
                WHERE task_id = ? AND file_name = ?
            """, (transfer['task_id'], transfer['file_name']))
            
            if not cursor.fetchone():
                # 生成视频ID
                import uuid
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                video_id = f"vid_{timestamp}_{uuid.uuid4().hex[:6]}"
                
                # 插入视频记录
                cursor.execute("""
                    INSERT INTO videos 
                    (video_id, task_id, device_id, file_name, file_path, 
                     file_size, checksum, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    video_id,
                    transfer['task_id'],
                    transfer['device_id'],
                    transfer['file_name'],
                    local_file,
                    transfer['file_size'],
                    transfer['checksum'],
                    datetime.now().isoformat()
                ))
                conn.commit()
                logger.info(f"✅ 视频记录已创建: {video_id} - {transfer['file_name']}")
            else:
                logger.debug(f"视频记录已存在: {transfer['file_name']}")
            
            conn.close()
        except Exception as e:
            logger.error(f"关联视频表失败: {e}")
    
    def add_transfer_task(self, task_id: str, device_id: str, file_name: str, 
                          file_size: int, checksum: str, remote_path: str) -> str:
        """添加文件传输任务"""
        import uuid
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        transfer_id = f"trans_{timestamp}_{uuid.uuid4().hex[:6]}"
        
        # 检查文件格式
        file_ext = os.path.splitext(file_name)[1].lower()
        if file_ext not in self.config["allowed_extensions"]:
            logger.warning(f"⚠️ 不支持的文件格式: {file_ext}，任务将被标记为失败")
            status = 'failed'
            error_msg = f"不支持的文件格式: {file_ext}"
        else:
            status = 'pending'
            error_msg = None
        
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO file_transfers 
            (transfer_id, task_id, device_id, file_name, file_size, checksum, 
             remote_path, status, error_msg, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            transfer_id, task_id, device_id, file_name, file_size, checksum,
            remote_path, status, error_msg, datetime.now().isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"📝 添加文件传输任务: {transfer_id}, 文件: {file_name}, 状态: {status}")
        return transfer_id
    
    def get_transfer_status(self, transfer_id: str) -> Optional[dict]:
        """获取传输状态"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM file_transfers WHERE transfer_id = ?", (transfer_id,))
            row = cursor.fetchone()
            conn.close()
            
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"获取传输状态失败: {e}")
            return None
    
    def get_pending_count(self) -> int:
        """获取待处理任务数量"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM file_transfers WHERE status = 'pending'")
            count = cursor.fetchone()[0]
            conn.close()
            return count
        except Exception as e:
            logger.error(f"获取待处理任务数量失败: {e}")
            return 0
    
    def get_transfers_by_status(self, status: str = None, limit: int = 100) -> List[dict]:
        """获取传输任务列表"""
        try:
            conn = sqlite3.connect('puppy.db')
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            if status:
                cursor.execute("""
                    SELECT * FROM file_transfers 
                    WHERE status = ? 
                    ORDER BY created_at DESC 
                    LIMIT ?
                """, (status, limit))
            else:
                cursor.execute("""
                    SELECT * FROM file_transfers 
                    ORDER BY created_at DESC 
                    LIMIT ?
                """, (limit,))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"获取传输任务列表失败: {e}")
            return []
    
    def get_stats(self) -> dict:
        """获取统计信息"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 总数
            cursor.execute("SELECT COUNT(*) FROM file_transfers")
            total = cursor.fetchone()[0]
            
            # 按状态统计
            cursor.execute("""
                SELECT status, COUNT(*) 
                FROM file_transfers 
                GROUP BY status
            """)
            by_status = {row[0]: row[1] for row in cursor.fetchall()}
            
            # 总大小
            cursor.execute("""
                SELECT SUM(file_size) 
                FROM file_transfers 
                WHERE status = 'completed'
            """)
            total_size = cursor.fetchone()[0] or 0
            
            # 今日新增
            today = datetime.now().strftime('%Y-%m-%d')
            cursor.execute("""
                SELECT COUNT(*) FROM file_transfers 
                WHERE date(created_at) = ?
            """, (today,))
            today_count = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                "total": total,
                "by_status": by_status,
                "total_size_bytes": total_size,
                "total_size_mb": round(total_size / 1024 / 1024, 2),
                "today_count": today_count
            }
        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {
                "total": 0,
                "by_status": {},
                "total_size_bytes": 0,
                "total_size_mb": 0,
                "today_count": 0
            }
    
    def retry_failed_transfers(self, limit: int = 10) -> int:
        """重试失败的传输任务"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE file_transfers 
                SET status = 'pending', retry_count = 0, error_msg = NULL 
                WHERE status = 'failed' AND retry_count < ?
                LIMIT ?
            """, (self.config["max_retry"], limit))
            
            affected = cursor.rowcount
            conn.commit()
            conn.close()
            
            if affected > 0:
                logger.info(f"已重试 {affected} 个失败任务")
            
            return affected
        except Exception as e:
            logger.error(f"重试失败任务出错: {e}")
            return 0
    
    def clean_old_transfers(self, days: int = 30) -> int:
        """清理旧传输记录"""
        try:
            conn = sqlite3.connect('puppy.db')
            cursor = conn.cursor()
            
            # 计算过期时间
            from datetime import timedelta
            cutoff = (datetime.now() - timedelta(days=days)).isoformat()
            
            cursor.execute("""
                DELETE FROM file_transfers 
                WHERE created_at < ? AND status IN ('completed', 'failed')
            """, (cutoff,))
            
            affected = cursor.rowcount
            conn.commit()
            conn.close()
            
            if affected > 0:
                logger.info(f"已清理 {affected} 条旧传输记录")
            
            return affected
        except Exception as e:
            logger.error(f"清理旧传输记录失败: {e}")
            return 0

# 创建全局实例
file_transfer_service = FileTransferService()

# 便捷函数
def get_file_transfer_service():
    """获取文件传输服务实例"""
    return file_transfer_service
