'''
:brief 基础设施状态键定义
:desc 定义核心基础设施组件的运行状态

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
'''


'''
事件总线订阅者总数
:type int
:values 非负整数，表示当前所有事件类型的订阅者总数
'''
KEY_EVENTBUS_SUBSCRIBERS_COUNT = "eventbus.subscribers_count"

'''
已发布的事件总数
:type int
:values 非负整数，累计发布的事件数量（自系统启动以来）
'''
KEY_EVENTBUS_EVENTS_PUBLISHED = "eventbus.events_published"


'''
数据缓冲区中的数据项数量
:type int
:values 非负整数，当前缓冲区中存储的数据项数量
'''
KEY_DATABUFFER_ITEMS_COUNT = "databuffer.items_count"

'''
数据缓冲区内存使用量
:type int
:values 非负整数，单位：字节（Bytes）
'''
KEY_DATABUFFER_MEMORY_USAGE = "databuffer.memory_usage"

