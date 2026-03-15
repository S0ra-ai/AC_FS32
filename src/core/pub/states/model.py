'''
:brief 模型管理器状态键定义
:desc 定义模型管理器的运行状态和模型注册信息

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
'''


'''
模型管理器初始化状态
:type bool
:values True - 模型管理器已初始化 | False - 模型管理器未初始化
'''
KEY_MODEL_MANAGER_INITIALIZED = "model_manager.initialized"

'''
模型管理器可用性状态
:type bool
:values True - 模型管理器可用 | False - 模型管理器不可用
'''
KEY_MODEL_MANAGER_AVAILABLE = "model_manager.available"

'''
已注册的模型数量
:type int
:values 非负整数，表示当前注册的模型总数
'''
KEY_MODEL_MANAGER_MODELS_COUNT = "model_manager.models_count"

