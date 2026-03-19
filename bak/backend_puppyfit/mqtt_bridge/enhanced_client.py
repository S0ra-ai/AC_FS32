"""
增强版MQTT客户端 - 支持文件传输通知和回执
使用config配置
"""
import json
import logging
import threading
import time
from typing import Callable, Dict, Any, Optional
import paho.mqtt.client as mqtt
from datetime import datetime

# 从config导入配置
from config import settings, MQTT_TOPICS, SFTP_CONFIG, FILE_TRANSFER_CONFIG
from service.file_transfer_service import file_transfer_service

logger = logging.getLogger(__name__)

class EnhancedMQTTClient:
    """增强版MQTT客户端"""
    
    def __init__(self):
        # 使用配置中的client_id
        self.client = mqtt.Client(client_id=settings.MQTT_CLIENT_ID)
        self.broker = settings.MQTT_BROKER
        self.port = settings.MQTT_PORT
        self.keepalive = settings.MQTT_KEEPALIVE
        self.username = settings.MQTT_USERNAME
        self.password = settings.MQTT_PASSWORD
        self.use_tls = settings.MQTT_USE_TLS
        self.connected = False
        self.message_handlers = {}
        
        # 设置用户名密码
        if self.username and self.password:
            self.client.username_pw_set(self.username, self.password)
            logger.info(f"设置MQTT认证: 用户名={self.username}")
        
        # 设置TLS
        if self.use_tls:
            self.client.tls_set()
            logger.info("启用MQTT TLS加密")
        
        # 设置回调
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        
        # 注册默认处理器
        self._register_default_handlers()
        
        logger.info(f"MQTT客户端初始化完成 - Broker: {self.broker}:{self.port}")
    
    def _on_connect(self, client, userdata, flags, rc):
        """连接成功回调"""
        if rc == 0:
            self.connected = True
            logger.info(f"✅ MQTT连接成功 - Broker: {self.broker}:{self.port}")
            # 订阅所有需要的主题
            self._subscribe_topics()
        else:
            error_msgs = {
                1: "连接拒绝 - 协议版本错误",
                2: "连接拒绝 - 标识符拒绝",
                3: "连接拒绝 - 服务器不可用",
                4: "连接拒绝 - 用户名或密码错误",
                5: "连接拒绝 - 未授权"
            }
            error_msg = error_msgs.get(rc, f"未知错误码: {rc}")
            logger.error(f"❌ MQTT连接失败: {error_msg}")
    
    def _on_disconnect(self, client, userdata, rc):
        """断开连接回调"""
        self.connected = False
        if rc != 0:
            logger.warning(f"⚠️ MQTT意外断开连接，错误码: {rc}，5秒后尝试重连")
            # 尝试重连
            threading.Timer(5.0, self.connect).start()
        else:
            logger.info("MQTT正常断开连接")
    
    def _on_message(self, client, userdata, msg):
        """收到消息回调"""
        try:
            topic = msg.topic
            payload = json.loads(msg.payload.decode('utf-8'))
            logger.info(f"📨 收到MQTT消息 - 主题: {topic}")
            logger.debug(f"消息内容: {payload}")
            
            # 查找对应的处理器
            handled = False
            for pattern, handler in self.message_handlers.items():
                if pattern in topic:
                    try:
                        handler(topic, payload)
                        handled = True
                    except Exception as e:
                        logger.error(f"处理器执行失败 {pattern}: {e}")
                    break
            
            if not handled:
                logger.warning(f"未找到处理器: {topic}")
                    
        except json.JSONDecodeError as e:
            logger.error(f"MQTT消息JSON解析失败: {e}, 原始数据: {msg.payload}")
        except Exception as e:
            logger.error(f"处理MQTT消息失败: {e}")
    
    def _subscribe_topics(self):
        """订阅所有需要的主题"""
        topics = [
            MQTT_TOPICS["file_notify"].replace("{device_id}", "+"),  # 文件就绪通知
            MQTT_TOPICS["data"].replace("{device_id}", "+"),         # 实时数据
            MQTT_TOPICS["event"].replace("{device_id}", "+"),        # 事件通知
            MQTT_TOPICS["log"].replace("{device_id}", "+"),          # 日志上报
        ]
        
        for topic in topics:
            result = self.client.subscribe(topic)
            if result[0] == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"✅ 订阅主题成功: {topic}")
            else:
                logger.error(f"❌ 订阅主题失败: {topic}")
    
    def _register_default_handlers(self):
        """注册默认消息处理器"""
        # 文件通知处理器
        self.register_handler("file/notify", self._handle_file_notify)
        
        # 数据处理器
        self.register_handler("data", self._handle_data)
        
        # 事件处理器
        self.register_handler("event", self._handle_event)
        
        # 日志处理器
        self.register_handler("log", self._handle_log)
    
    def register_handler(self, topic_pattern: str, handler: Callable):
        """注册消息处理器"""
        self.message_handlers[topic_pattern] = handler
        logger.info(f"📝 注册处理器: {topic_pattern}")
    
    def _handle_file_notify(self, topic: str, payload: dict):
        """处理文件就绪通知"""
        try:
            # 从主题中提取device_id
            device_id = topic.split('/')[-1]
            logger.info(f"📁 设备 {device_id} 文件就绪: {payload.get('file_name')}")
            
            # 提取文件信息
            task_id = payload.get("task_id")
            file_name = payload.get("file_name")
            file_size = payload.get("file_size")
            file_checksum = payload.get("file_checksum")
            storage_path = payload.get("storage_path")
            
            if not all([task_id, file_name, file_size, file_checksum]):
                logger.error(f"文件通知缺少必要字段: {payload}")
                return
            
            # 添加传输任务
            transfer_id = file_transfer_service.add_transfer_task(
                task_id=task_id,
                device_id=device_id,
                file_name=file_name,
                file_size=file_size,
                checksum=file_checksum,
                remote_path=storage_path
            )
            
            logger.info(f"✅ 已添加传输任务: {transfer_id}, 文件: {file_name}")
            
            # 立即发送回执
            self.send_file_status(device_id, task_id, transfer_id, "received")
            
        except Exception as e:
            logger.error(f"处理文件通知失败: {e}")
    
    def _handle_data(self, topic: str, payload: dict):
        """处理实时数据"""
        try:
            device_id = topic.split('/')[-1]
            logger.debug(f"📊 设备 {device_id} 实时数据: {payload}")
            # TODO: 存储实时数据到数据库
        except Exception as e:
            logger.error(f"处理实时数据失败: {e}")
    
    def _handle_event(self, topic: str, payload: dict):
        """处理事件通知"""
        try:
            device_id = topic.split('/')[-1]
            event_type = payload.get("type", "unknown")
            logger.info(f"🎯 设备 {device_id} 事件: {event_type}")
            # TODO: 处理特定事件
        except Exception as e:
            logger.error(f"处理事件失败: {e}")
    
    def _handle_log(self, topic: str, payload: dict):
        """处理日志上报"""
        try:
            device_id = topic.split('/')[-1]
            level = payload.get("level", "info")
            message = payload.get("message", "")
            logger.info(f"📋 设备 {device_id} 日志 [{level}]: {message}")
            # TODO: 存储日志到数据库
        except Exception as e:
            logger.error(f"处理日志失败: {e}")
    
    def connect(self):
        """连接MQTT服务器"""
        try:
            logger.info(f"🔄 正在连接MQTT服务器 {self.broker}:{self.port}...")
            self.client.connect(self.broker, self.port, self.keepalive)
            self.client.loop_start()
            logger.info("✅ MQTT客户端启动成功")
            return True
        except Exception as e:
            logger.error(f"❌ MQTT连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开连接"""
        if self.connected:
            self.client.loop_stop()
            self.client.disconnect()
            logger.info("✅ MQTT客户端已停止")
    
    def publish(self, topic: str, payload: dict, qos: int = 1):
        """发布消息"""
        try:
            # 如果topic没有前缀，添加前缀
            if not topic.startswith(settings.MQTT_TOPIC_PREFIX):
                full_topic = f"{settings.MQTT_TOPIC_PREFIX}/{topic}"
            else:
                full_topic = topic
            
            result = self.client.publish(full_topic, json.dumps(payload), qos=qos)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.debug(f"📤 发布消息成功: {full_topic}")
            else:
                logger.error(f"❌ 发布消息失败: {full_topic}, 错误码: {result.rc}")
        except Exception as e:
            logger.error(f"发布消息异常: {e}")
    
    def send_command(self, device_id: str, command: dict):
        """发送控制命令"""
        topic = MQTT_TOPICS["control"].format(device_id=device_id)
        self.publish(topic, command, qos=1)
        logger.info(f"📤 发送命令到设备 {device_id}: {command}")
    
    def send_file_status(self, device_id: str, task_id: str, transfer_id: str, status: str):
        """发送文件传输状态"""
        topic = MQTT_TOPICS["file_status"].format(device_id=device_id)
        payload = {
            "transfer_id": transfer_id,
            "task_id": task_id,
            "status": status,
            "timestamp": int(time.time()),
            "message": f"文件传输{status}"
        }
        self.publish(topic, payload)
        logger.info(f"📤 发送文件状态: {device_id} - {status}")

# 创建全局实例
mqtt_client = EnhancedMQTTClient()

# 自动连接（在导入时连接）
def init_mqtt():
    """初始化MQTT连接"""
    return mqtt_client.connect()

# 如果直接运行此模块，测试连接
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("测试MQTT连接...")
    mqtt_client.connect()
    time.sleep(2)
    mqtt_client.disconnect()
