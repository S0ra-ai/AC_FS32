"""
MQTT桥接模块
"""
from .enhanced_client import mqtt_client

__all__ = ['mqtt_client']

# 自动启动MQTT连接
mqtt_client.connect()
