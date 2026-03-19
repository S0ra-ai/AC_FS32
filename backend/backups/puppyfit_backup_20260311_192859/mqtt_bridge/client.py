import asyncio
import json
import logging
import threading
from typing import Optional
from datetime import datetime
import paho.mqtt.client as mqtt

from config import settings
from .command_handler import MQTTCommandHandler

logger = logging.getLogger(__name__)

class MQTTClient:
    def __init__(self):
        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        
        self.broker = settings.MQTT_BROKER
        self.port = settings.MQTT_PORT
        self.is_connected = False
        self.loop = None
        self.mqtt_thread = None
        self.command_handler = None
        
    def _on_connect(self, client, userdata, flags, rc):
        """连接回调"""
        if rc == 0:
            self.is_connected = True
            logger.info(f"Connected to MQTT broker at {self.broker}:{self.port}")
            
            # 订阅所有需要的主题
            self.client.subscribe("puppy/data/#")
            self.client.subscribe("puppy/event/#")
            self.client.subscribe("puppy/control/#")
        else:
            self.is_connected = False
            logger.error(f"Failed to connect to MQTT broker, return code {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """断开连接回调"""
        self.is_connected = False
        logger.warning(f"Disconnected from MQTT broker, rc: {rc}")
    
    def _on_message(self, client, userdata, msg):
        """消息接收回调（同步函数）"""
        try:
            payload = json.loads(msg.payload.decode())
            logger.info(f"MQTT received: {msg.topic} -> {payload}")
            
            # 异步处理消息
            if self.loop:
                asyncio.run_coroutine_threadsafe(
                    self._process_message(msg.topic, payload),
                    self.loop
                )
            else:
                logger.warning("Event loop not available")
            
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")
    
    async def _process_message(self, topic: str, payload: dict):
        """异步处理消息"""
        try:
            if topic.startswith("puppy/data/"):
                await self._handle_realtime_data(payload)
            elif topic.startswith("puppy/event/"):
                await self._handle_event(payload)
            elif topic.startswith("puppy/control/"):
                await self._handle_control(payload)
        except Exception as e:
            logger.error(f"Error in message handler: {e}")
    
    async def _handle_realtime_data(self, payload: dict):
        """处理实时数据（心跳等）"""
        if self.command_handler:
            await self.command_handler.handle_realtime_data(payload)
        else:
            device_id = payload.get('device_id')
            battery = payload.get('battery')
            logger.info(f"Heartbeat from {device_id}: battery={battery}%")
    
    async def _handle_event(self, payload: dict):
        """处理事件"""
        if self.command_handler:
            await self.command_handler.handle_event(payload)
        else:
            logger.info(f"Event from device: {payload}")
    
    async def _handle_control(self, payload: dict):
        """处理控制命令"""
        if self.command_handler:
            device_id = payload.get('device_id', 'unknown')
            # 创建异步任务处理命令，避免阻塞
            asyncio.create_task(self.command_handler.handle_command(device_id, payload))
            logger.info(f"已创建控制命令处理任务 for device {device_id}")
        else:
            logger.warning("收到控制命令但没有命令处理器")
    
    async def set_command_handler(self, device_id: str):
        """设置命令处理器"""
        logger.info(f"正在设置命令处理器 for device {device_id}")
        self.command_handler = MQTTCommandHandler(self)
        self.command_handler.device_id = device_id
        logger.info(f"命令处理器已设置 for device {device_id}")
    
    async def connect(self):
        """连接MQTT broker"""
        self.loop = asyncio.get_event_loop()
        
        def _connect():
          try:
              logger.info(f"正在连接 MQTT broker: {self.broker}:{self.port}")
              logger.info(f"Client ID: {settings.MQTT_CLIENT_ID}")
              logger.info(f"Username: {settings.MQTT_USERNAME}")

              self.client.connect(self.broker, self.port, settings.MQTT_KEEPALIVE)
              self.client.loop_forever()
          except Exception as e:
              logger.error(f"MQTT连接失败: {e}")
              logger.exception("详细错误:")
        
        self.mqtt_thread = threading.Thread(target=_connect, daemon=True)
        self.mqtt_thread.start()
        logger.info("MQTT client started in background thread")
    
    async def disconnect(self):
        """断开连接"""
        self.client.disconnect()
        self.client.loop_stop()
        logger.info("MQTT client disconnected")
    
    async def publish(self, topic: str, payload: dict, qos: int = 1):
        """发布消息"""
        if not self.is_connected:
            logger.warning("MQTT not connected, cannot publish")
            return
        
        try:
            self.client.publish(topic, json.dumps(payload), qos=qos)
            logger.debug(f"Published to {topic}")
        except Exception as e:
            logger.error(f"Failed to publish MQTT message: {e}")
