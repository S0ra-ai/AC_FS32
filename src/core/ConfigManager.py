'''
:brief 统一配置管理器
:description
    提供配置文件的统一加载、缓存、热重载、版本管理功能。
    所有子模块应通过 ConfigManager 加载配置。

:author k1d
:date 2026/02/05
:version 1.1.0
:history
    1.1.0 - 2026/03/21
        :brief 修复单例__init__双重检查锁竞态, _initialized检查移入_lock保护
    1.0.0 - 2026/02/05
        :brief 初始版本
'''
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ConfigMeta:
    '''
    :brief 配置元数据
    '''
    version: str = "1.0.0"
    module: str = ""
    description: str = ""


@dataclass
class ConfigEntry:
    '''
    :brief 配置条目（内部使用）
    '''
    name: str
    data: Dict[str, Any]
    meta: ConfigMeta
    file_path: Path
    last_modified: float = 0.0


class ConfigManager:
    '''
    :brief 统一配置管理器（单例）
    :desc
        提供以下功能：
        1. 配置文件加载与缓存
        2. 配置热重载
        3. 版本管理
        4. 默认值合并
    
    :example 使用示例
        ```python
        config_mgr = ConfigManager.get_instance()
        config_mgr.initialize(config_path)
        
        # 加载配置
        config = config_mgr.load("voice_recognition")
        
        # 热重载
        config = config_mgr.reload("voice_recognition")
        
        # 获取带默认值的配置
        config = config_mgr.load_with_defaults("voice_recognition", defaults)
        ```
    '''
    
    _instance: Optional['ConfigManager'] = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        with self._lock:
            if self._initialized:
                return
            
            self._config_path: Optional[Path] = None
            self._cache: Dict[str, ConfigEntry] = {}
            self._cache_lock = threading.RLock()
            self._migration_handlers: Dict[str, List[Callable]] = {}
            self._initialized = True
        
        logger.debug("ConfigManager singleton created")
    
    def initialize(self, config_path: Path) -> None:
        '''
        :brief 初始化配置管理器
        :param config_path: 配置文件目录路径
        '''
        self._config_path = Path(config_path)
        if not self._config_path.exists():
            self._config_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"Created config directory: {self._config_path}")
        
        logger.info(f"ConfigManager initialized with path: {self._config_path}")
    
    @classmethod
    def get_instance(cls) -> 'ConfigManager':
        '''
        :brief 获取单例实例
        :return: ConfigManager 实例
        '''
        return cls()
    
    def load(self, name: str, use_cache: bool = True) -> Dict[str, Any]:
        '''
        :brief 加载配置文件
        :param name: 配置名称（不含 .json 后缀）
        :param use_cache: 是否使用缓存
        :return: 配置字典（不含 _meta）
        
        :raises FileNotFoundError: 配置文件不存在
        :raises json.JSONDecodeError: JSON 解析失败
        '''
        if self._config_path is None:
            raise RuntimeError("ConfigManager not initialized. Call initialize() first.")
        
        with self._cache_lock:
            # 检查缓存
            if use_cache and name in self._cache:
                entry = self._cache[name]
                # 检查文件是否被修改
                try:
                    current_mtime = entry.file_path.stat().st_mtime
                except OSError:
                    current_mtime = 0
                if current_mtime <= entry.last_modified:
                    logger.debug(f"Config '{name}' loaded from cache")
                    return self._strip_meta(entry.data)
            
            # 从文件加载（直接 open 避免 exists() 检查的 TOCTOU 竞态）
            file_path = self._config_path / f"{name}.json"
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except FileNotFoundError:
                raise FileNotFoundError(f"Config file not found: {file_path}")
            
            # 解析元数据
            meta = self._parse_meta(data)
            
            # 缓存（stat 可能失败，用 try 保护）
            try:
                mtime = file_path.stat().st_mtime
            except OSError:
                mtime = 0.0
            self._cache[name] = ConfigEntry(
                name=name,
                data=data,
                meta=meta,
                file_path=file_path,
                last_modified=mtime
            )
            
            logger.debug(f"Config '{name}' loaded from file (version: {meta.version})")
            return self._strip_meta(data)
    
    def reload(self, name: str) -> Dict[str, Any]:
        '''
        :brief 重新加载配置（强制刷新缓存）
        :param name: 配置名称
        :return: 配置字典
        '''
        with self._cache_lock:
            self._cache.pop(name, None)
        return self.load(name, use_cache=False)
    
    def load_with_defaults(
        self,
        name: str,
        defaults: Dict[str, Any],
        use_cache: bool = True
    ) -> Dict[str, Any]:
        '''
        :brief 加载配置并合并默认值
        :param name: 配置名称
        :param defaults: 默认值字典
        :param use_cache: 是否使用缓存
        :return: 合并后的配置字典
        '''
        try:
            config = self.load(name, use_cache)
        except FileNotFoundError:
            logger.warning(f"Config '{name}' not found, using defaults")
            config = {}
        
        # 深度合并
        return self._deep_merge(defaults, config)
    
    def save(self, name: str, data: Dict[str, Any], version: str = "1.0.0") -> None:
        '''
        :brief 保存配置到文件
        :param name: 配置名称
        :param data: 配置数据
        :param version: 版本号
        '''
        if self._config_path is None:
            raise RuntimeError("ConfigManager not initialized. Call initialize() first.")
        
        file_path = self._config_path / f"{name}.json"
        
        # 添加元数据
        save_data = {
            "_meta": {
                "version": version,
                "module": name,
                "description": f"Configuration for {name}"
            },
            **data
        }
        
        # 写入临时文件再原子重命名，防止写入中途崩溃导致文件损坏
        tmp_fd, tmp_path = tempfile.mkstemp(
            dir=str(file_path.parent), suffix='.tmp'
        )
        try:
            with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
                json.dump(save_data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, str(file_path))
        except BaseException:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
        
        # 更新缓存
        with self._cache_lock:
            self._cache.pop(name, None)
        
        logger.info(f"Config '{name}' saved to {file_path}")
    
    def get_version(self, name: str) -> str:
        '''
        :brief 获取配置版本号
        :param name: 配置名称
        :return: 版本号字符串
        '''
        with self._cache_lock:
            if name in self._cache:
                return self._cache[name].meta.version
        
        # 加载并返回版本
        self.load(name)
        with self._cache_lock:
            return self._cache[name].meta.version
    
    def exists(self, name: str) -> bool:
        '''
        :brief 检查配置文件是否存在
        :param name: 配置名称
        :return: 存在返回 True
        '''
        if self._config_path is None:
            return False
        return (self._config_path / f"{name}.json").exists()
    
    def list_configs(self) -> List[str]:
        '''
        :brief 列出所有配置文件
        :return: 配置名称列表
        '''
        if self._config_path is None:
            return []
        return [f.stem for f in self._config_path.glob("*.json")]
    
    def clear_cache(self, name: Optional[str] = None) -> None:
        '''
        :brief 清除缓存
        :param name: 配置名称，None 表示清除所有
        '''
        with self._cache_lock:
            if name:
                self._cache.pop(name, None)
            else:
                self._cache.clear()
        logger.debug(f"Cache cleared: {name or 'all'}")
    
    def register_migration(self, name: str, handler: Callable[[Dict, str, str], Dict]) -> None:
        '''
        :brief 注册配置迁移处理器
        :param name: 配置名称
        :param handler: 迁移函数，签名: (data, from_version, to_version) -> data
        '''
        if name not in self._migration_handlers:
            self._migration_handlers[name] = []
        self._migration_handlers[name].append(handler)
        logger.debug(f"Migration handler registered for '{name}'")
    
    def migrate(self, name: str, target_version: str) -> bool:
        '''
        :brief 执行配置迁移
        :param name: 配置名称
        :param target_version: 目标版本
        :return: 成功返回 True
        '''
        if name not in self._migration_handlers:
            return True
        
        current_version = self.get_version(name)
        if current_version == target_version:
            return True
        
        data = self.load(name)
        data_with_meta = {"_meta": {"version": current_version}, **data}
        
        for handler in self._migration_handlers[name]:
            try:
                data_with_meta = handler(data_with_meta, current_version, target_version)
            except Exception as e:
                logger.error(f"Migration failed for '{name}': {e}")
                return False
        
        self.save(name, self._strip_meta(data_with_meta), target_version)
        logger.info(f"Config '{name}' migrated from {current_version} to {target_version}")
        return True
    
    def _parse_meta(self, data: Dict[str, Any]) -> ConfigMeta:
        '''
        :brief 解析配置元数据
        '''
        meta_dict = data.get("_meta", {})
        return ConfigMeta(
            version=meta_dict.get("version", "1.0.0"),
            module=meta_dict.get("module", ""),
            description=meta_dict.get("description", "")
        )
    
    def _strip_meta(self, data: Dict[str, Any]) -> Dict[str, Any]:
        '''
        :brief 移除元数据字段
        '''
        return {k: v for k, v in data.items() if k != "_meta"}
    
    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        '''
        :brief 深度合并字典
        :param base: 基础字典（默认值）
        :param override: 覆盖字典
        :return: 合并后的字典
        '''
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result


# 便捷函数
def get_config_manager() -> ConfigManager:
    '''
    :brief 获取全局配置管理器实例
    :return: ConfigManager 实例
    '''
    return ConfigManager.get_instance()


__all__ = [
    'ConfigManager',
    'ConfigMeta',
    'get_config_manager',
]
