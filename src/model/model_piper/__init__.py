#!/usr/bin/env python3
'''
:brief Piper TTS 模型加载器
:desc 管理 Piper TTS 模型的下载、验证和路径管理，符合项目的 ModelLoader 接口规范

:author xwj
:date 2026/01/09
:version 1.0.0
:history
    1.0.0 - 2026/01/09
        :brief 初始版本
'''
import logging
import os
import requests
from pathlib import Path
from typing import Optional, List, Dict, Any
from core.init.model import ModelLoader

logger = logging.getLogger("model.piper")

# 支持的模型列表
SUPPORTED_MODELS = [
    "zh_CN-huayan-medium"
]

class PiperModelLoader(ModelLoader):
    '''
    :brief Piper TTS模型加载器
    :desc 用于管理Piper TTS模型的下载、验证和路径管理
    '''
    
    model_name = "model_piper"
    default_size = "zh_CN-huayan-medium"
    
    def __init__(self, model_dir: Optional[Path] = None):
        '''
        :brief 初始化模型加载器
        :param model_dir: 模型存储目录
        '''
        # 设置模型目录
        if model_dir is None:
            self.model_dir = Path(__file__).parent
        else:
            self.model_dir = model_dir
        
        # 创建模型目录（如果不存在）
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"PiperModelLoader initialized, model_dir: {self.model_dir}")
    
    def initialize(
        self,
        *,
        first_start: bool,
        default_size: Optional[str],
        verify_by_loading: bool,
        event_bus=None,
    ) -> None:
        '''
        :brief 初始化 Piper TTS 模型
        :desc 验证模型文件，缺失时尝试下载
        '''
        size = default_size or self.default_size

        _, ok = self.verify(size=size, load=False)
        if not ok:
            if first_start:
                logger.info(f"Piper model missing, attempting install: {size}")
                _, success = self.install(size=size)
                if not success:
                    logger.error(f"Failed to install Piper model: {size}")
                    return

                _, verified = self.verify(size=size, load=verify_by_loading)
                if not verified:
                    logger.error(f"Piper model verification failed after install: {size}")
                return

        if ok and verify_by_loading:
            _, verified = self.verify(size=size, load=True)
            if not verified:
                logger.warning(f"Piper model load verification failed: {size}")
    
    def get_allSizes(self) -> List[str]:
        '''
        :brief 获取支持的所有模型尺寸
        :return: 模型尺寸列表
        '''
        return SUPPORTED_MODELS
    
    def install(self, size: Optional[str] = None) -> tuple[str, bool]:
        '''
        :brief 下载/安装模型
        :param size: 模型尺寸，None 表示安装所有
        :return: (模型尺寸, 是否成功)
        '''
        # 如果没有指定尺寸，使用默认尺寸
        if size is None:
            size = self.default_size
        
        # 检查模型是否在支持列表中
        if size not in SUPPORTED_MODELS:
            logger.error(f"Unsupported model: {size}")
            return size, False
        
        # 模型文件URL
        base_url = "https://huggingface.co/rhasspy/piper-voices/resolve/main/zh/zh_CN/huayan/medium/"
        files = [
            f"{size}.onnx",
            f"{size}.onnx.json"
        ]
        
        # 下载所有文件
        success = True
        for filename in files:
            url = f"{base_url}{filename}"
            save_path = self.model_dir / filename
            
            # 如果文件已经存在，跳过下载
            if save_path.exists():
                logger.info(f"Model file already exists: {save_path}")
                continue
            
            try:
                logger.info(f"Downloading: {url} -> {save_path}")
                
                # 下载文件，添加超时处理
                response = requests.get(url, stream=True, timeout=60)
                response.raise_for_status()
                
                total_size = int(response.headers.get('content-length', 0))
                downloaded_size = 0
                last_progress = 0
                
                with open(save_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded_size += len(chunk)
                            
                            if total_size > 0:
                                progress = int((downloaded_size / total_size) * 100)
                                # 每10%更新一次日志，避免日志过多
                                if progress >= last_progress + 10:
                                    logger.info(f"Download progress: {progress}%")
                                    last_progress = progress
                
                logger.info(f"Download completed: {save_path}")
            except requests.exceptions.Timeout:
                logger.error(f"Failed to download {filename}: Request timed out")
                success = False
            except requests.exceptions.HTTPError as e:
                logger.error(f"Failed to download {filename}: HTTP error {e.response.status_code}")
                success = False
            except Exception as e:
                logger.error(f"Failed to download {filename}: {e}")
                success = False
        
        return size, success
    
    def verify(self, size: Optional[str] = None, load: bool = False) -> tuple[str, bool]:
        '''
        :brief 验证模型是否有效
        :param size: 模型尺寸，None 则使用默认尺寸
        :param load: 是否通过加载模型来验证（较慢但更可靠）
        :return: (模型尺寸, 是否有效)
        '''
        # 如果没有指定尺寸，使用默认尺寸
        if size is None:
            size = self.default_size
        
        # 检查模型是否在支持列表中
        if size not in SUPPORTED_MODELS:
            logger.error(f"Unsupported model: {size}")
            return size, False
        
        # 检查模型文件是否存在
        model_path = self.model_dir / f"{size}.onnx"
        config_path = self.model_dir / f"{size}.onnx.json"
        
        if not model_path.exists():
            logger.error(f"Model file not found: {model_path}")
            return size, False
        
        if not config_path.exists():
            logger.error(f"Config file not found: {config_path}")
            return size, False
        
        logger.info(f"Model files found: {model_path} and {config_path}")
        
        # 如果需要加载模型验证
        if load:
            try:
                from piper.voice import PiperVoice
                
                logger.info(f"Loading model to verify: {size}")
                voice = PiperVoice.load(model_path, config_path)
                logger.info(f"Model verified successfully: {size}")
                return size, True
            except Exception as e:
                logger.error(f"Failed to load model: {e}")
                return size, False
        
        return size, True
    
    def get_model_path(self, size: Optional[str] = None, extension: str = ".onnx") -> Optional[Path]:
        '''
        :brief 获取模型文件路径
        :param size: 模型尺寸，None 则使用默认尺寸
        :param extension: 文件扩展名
        :return: 模型文件路径
        '''
        if size is None:
            size = self.default_size
        
        return self.model_dir / f"{size}{extension}"
    
    def get_config_path(self, size: Optional[str] = None) -> Optional[Path]:
        '''
        :brief 获取模型配置文件路径
        :param size: 模型尺寸，None 则使用默认尺寸
        :return: 配置文件路径
        '''
        if size is None:
            size = self.default_size
        
        return self.model_dir / f"{size}.onnx.json"

# 如果直接运行该文件，执行测试
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, 
        format="[%(levelname)s] %(name)s: %(message)s"
    )
    
    loader = PiperModelLoader()
    
    try:
        # 下载模型
        size, success = loader.install()
        logger.info(f"Model install result: {size}, {success}")
        
        # 验证模型
        size, valid = loader.verify(load=True)
        logger.info(f"Model verify result: {size}, {valid}")
    except KeyboardInterrupt:
        logger.warning("Operation cancelled by user.")
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
