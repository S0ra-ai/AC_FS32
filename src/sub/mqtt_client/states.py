"""
:brief MQTT 客户端状态键定义
:desc 定义 MQTT 客户端在 StateStore 中的状态键

:author
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
"""

"""
MQTT 连接状态
:type bool
:values True=已连接, False=未连接
"""
KEY_MQTT_CONNECTED = "mqtt_client.connected"

"""
MQTT Broker 地址
:type str
:values 如 "mqtt://broker.example.com:1883"
"""
KEY_MQTT_BROKER_URL = "mqtt_client.broker_url"

"""
设备 ID
:type str
:values 如 "car-001", "test-001"
"""
KEY_MQTT_DEVICE_ID = "mqtt_client.device_id"

"""
最后心跳时间
:type float
:values Unix 时间戳
"""
KEY_MQTT_LAST_HEARTBEAT = "mqtt_client.last_heartbeat"

"""
发送消息计数
:type int
:values 累计发送消息数
"""
KEY_MQTT_MSG_SENT = "mqtt_client.msg_sent"

"""
接收消息计数
:type int
:values 累计接收消息数
"""
KEY_MQTT_MSG_RECEIVED = "mqtt_client.msg_received"
