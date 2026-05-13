"""
:brief WebSocket 流客户端状态键定义

:author
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
"""

"""
WebSocket 连接状态
:type bool
:values True=已连接, False=未连接
"""
KEY_WS_CONNECTED = "ws_streamer.connected"

"""
WebSocket 服务器地址
:type str
:values 如 "ws://server:8080/ws/stream/car-001"
"""
KEY_WS_SERVER_URL = "ws_streamer.server_url"

"""
发送帧计数
:type int
:values 累计发送帧数
"""
KEY_WS_FRAMES_SENT = "ws_streamer.frames_sent"

"""
接收帧计数
:type int
:values 累计接收帧数
"""
KEY_WS_FRAMES_RECEIVED = "ws_streamer.frames_received"
