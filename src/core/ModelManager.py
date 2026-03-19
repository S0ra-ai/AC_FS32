'''
:brief 模型管理器
:desc
    提供统一的模型注册、查询、验证和路径管理接口。
    其他子模块通过此管理器获取模型信息和路径。

:author k1d
:date 2026/01/04
:version 0.1.0
:history
    0.1.0 - 2026/01/04
        :brief 初始版本
'''
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from core.init.model import ModelLoader

logger = logging.getLogger("ModelManager")


class ModelManager:
    '''
    :brief 模型管理器单例
    :desc
        提供以下功能：
        1. 查询已注册的模型列表
        2. 验证模型是否存在
        3. 获取模型文件路径
        4. 获取模型所在目录
        5. 获取模型支持的尺寸
    '''
    
    _instance: Optional['ModelManager'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._models: Dict[str, 'ModelLoader'] = {}
        self._initialized = True
        logger.debug("ModelManager initialized")
    
    def register(self, model_name: str, loader: 'ModelLoader') -> None:
        '''
        :brief 注册一个模型加载器
        
        :param model_name: 模型名称
        :param loader: 模型加载器实例
        '''
        if model_name in self._models:
            logger.warning(f"Model '{model_name}' is already registered. Overwriting.")
        
        self._models[model_name] = loader
        logger.debug(f"Registered model: {model_name}")
    
    def is_registered(self, model_name: str) -> bool:
        '''
        :brief 检查模型是否已注册
        
        :param model_name: 模型名称
        :return: 是否已注册
        '''
        return model_name in self._models
    
    def get_model_list(self) -> List[str]:
        '''
        :brief 获取所有已注册的模型名称列表
        
        :return: 模型名称列表
        '''
        return list(self._models.keys())
    
    def get_model_dir(self, model_name: str) -> Optional[Path]:
        '''
        :brief 获取模型文件所在目录
        
        :param model_name: 模型名称
        :return: 模型目录路径，如果模型未注册则返回 None
        
        :example
            >>> manager = ModelManager()
            >>> model_dir = manager.get_model_dir("model_whisper")
            >>> print(model_dir)  # e:/Project/AC_FS32/src/model/model_whisper
        '''
        loader = self._models.get(model_name)
        if loader is None:
            logger.warning(f"Model '{model_name}' is not registered")
            return None
        
        return loader.model_dir
    
    def get_model_path(
        self, 
        model_name: str, 
        size: Optional[str] = None,
        extension: str = ".pt"
    ) -> Optional[Path]:
        '''
        :brief 获取模型文件的完整路径
        
        :param model_name: 模型名称
        :param size: 模型尺寸，None 则使用默认尺寸
        :param extension: 文件扩展名，默认 .pt
        :return: 模型文件路径，如果模型未注册则返回 None
        
        :example
            >>> manager = ModelManager()
            >>> model_path = manager.get_model_path("model_whisper", "base")
            >>> print(model_path)  # e:/Project/AC_FS32/src/model/model_whisper/base.pt
        '''
        loader = self._models.get(model_name)
        if loader is None:
            logger.warning(f"Model '{model_name}' is not registered")
            return None
        
        if loader.model_dir is None:
            logger.warning(f"Model '{model_name}' has no model_dir")
            return None
        
        # 使用指定尺寸或默认尺寸
        target_size = size or loader.default_size
        if target_size is None:
            logger.warning(f"Model '{model_name}' has no default size and none specified")
            return None
        
        return loader.model_dir / f"{target_size}{extension}"
    
    def verify_model(
        self, 
        model_name: str, 
        size: Optional[str] = None,
        load: bool = False
    ) -> bool:
        '''
        :brief 验证模型是否存在且有效
        
        :param model_name: 模型名称
        :param size: 模型尺寸，None 则使用默认尺寸
        :param load: 是否通过加载模型来验证（较慢但更可靠）
        :return: 模型是否有效
        
        :example
            >>> manager = ModelManager()
            >>> if manager.verify_model("model_whisper", "base"):
            >>>     print("Model is ready")
        '''
        loader = self._models.get(model_name)
        if loader is None:
            logger.warning(f"Model '{model_name}' is not registered")
            return False
        
        try:
            _, is_valid = loader.verify(size=size, load=load)
            return is_valid
        except Exception as e:
            logger.error(f"Failed to verify model '{model_name}': {e}")
            return False
    
    def get_supported_sizes(self, model_name: str) -> List[str]:
        '''
        :brief 获取模型支持的所有尺寸
        
        :param model_name: 模型名称
        :return: 支持的尺寸列表，如果模型未注册则返回空列表
        
        :example
            >>> manager = ModelManager()
            >>> sizes = manager.get_supported_sizes("model_whisper")
            >>> print(sizes)  # ['tiny', 'base', 'small', 'medium', 'large', ...]
        '''
        loader = self._models.get(model_name)
        if loader is None:
            logger.warning(f"Model '{model_name}' is not registered")
            return []
        
        try:
            return loader.get_allSizes()
        except Exception as e:
            logger.error(f"Failed to get sizes for model '{model_name}': {e}")
            return []
    
    def get_default_size(self, model_name: str) -> Optional[str]:
        '''
        :brief 获取模型的默认尺寸
        
        :param model_name: 模型名称
        :return: 默认尺寸，如果模型未注册则返回 None
        '''
        loader = self._models.get(model_name)
        if loader is None:
            logger.warning(f"Model '{model_name}' is not registered")
            return None
        
        return loader.default_size
    
    def get_model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        '''
        :brief 获取模型的完整信息
        
        :param model_name: 模型名称
        :return: 包含模型信息的字典，如果模型未注册则返回 None
        
        :example
            >>> manager = ModelManager()
            >>> info = manager.get_model_info("model_whisper")
            >>> print(info)
            {
                'name': 'model_whisper',
                'dir': Path('e:/Project/AC_FS32/src/model/model_whisper'),
                'default_size': 'base',
                'supported_sizes': ['tiny', 'base', 'small', 'medium', 'large'],
                'default_path': Path('e:/Project/AC_FS32/src/model/model_whisper/base.pt')
            }
        '''
        if not self.is_registered(model_name):
            logger.warning(f"Model '{model_name}' is not registered")
            return None
        
        loader = self._models[model_name]
        
        return {
            'name': model_name,
            'dir': loader.model_dir,
            'default_size': loader.default_size,
            'supported_sizes': self.get_supported_sizes(model_name),
            'default_path': self.get_model_path(model_name),
        }
    
    @classmethod
    def get_instance(cls) -> 'ModelManager':
        '''
        :brief 获取单例实例
        
        :return: ModelManager 实例
        '''
        return cls()


# 提供便捷的全局访问函数
def get_model_manager() -> ModelManager:
    '''
    :brief 获取全局模型管理器实例
    
    :return: ModelManager 实例
    '''
    return ModelManager.get_instance()


__all__ = [
    'ModelManager',
    'get_model_manager',
]
