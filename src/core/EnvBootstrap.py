'''
:brief 环境变量初始化引导
:desc 首次启动时读取 .env 文件，将配置写入 config/ 下的 JSON 文件。
      写入完成后标记 env_imported=true，后续启动跳过。

:author Copilot
:date 2026/03/18
:version 2.1.0
:history
    2.1.0 - 2026/03/22
        :brief 新增 AC_FS32_DEBUG 映射 → system.json debug.enabled
    2.0.0 - 2026/03/18
        :brief 重构 LLM 提供商映射：aliyun/openai → local/cloud 通用格式
    1.0.0 - 2026/03/18
        :brief 初始版本
'''

import json
import os
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional

from sub.logger import Logger

logger = Logger.get_logger("EnvBootstrap")

# 环境变量 → 配置文件映射
_ENV_MAPPINGS = [
    # (env_var, config_name, json_path, transform)
    # --- system.json ---
    ("AC_FS32_DEBUG", "system", "debug.enabled", "_parse_bool"),
    ("AC_FS32_PLATFORM", "system", "platform.type", "_parse_platform"),
    ("AC_FS32_MONITOR_ENABLED", "system", "monitor.enabled", "_parse_bool"),
    ("AC_FS32_MONITOR_HOST", "system", "monitor.host", None),
    ("AC_FS32_MONITOR_PORT", "system", "monitor.port", "_parse_int"),
    ("AC_FS32_LOG_LEVEL", "system", "logging.default_level", "_parse_upper"),
    ("AC_FS32_SERVER_HOST", "system", "server.host", None),
    ("AC_FS32_SERVER_API_BASE", "system", "server.api_base", None),
    # --- mqtt_client.json ---
    ("AC_FS32_MQTT_BROKER", "mqtt_client", "broker.host", None),
    ("AC_FS32_MQTT_PORT", "mqtt_client", "broker.port", "_parse_int"),
    ("AC_FS32_MQTT_USERNAME", "mqtt_client", "broker.username", None),
    ("AC_FS32_MQTT_PASSWORD", "mqtt_client", "broker.password", None),
    # --- llm_service.json ---
    ("AC_FS32_LLM_PROVIDER", "llm_service", "default_provider", None),
    ("AC_FS32_LLM_BASE_URL", "llm_service", "providers.local.base_url", None),
    ("AC_FS32_LLM_API_KEY", "llm_service", "providers.local.api_key", None),
    ("AC_FS32_LLM_MODEL", "llm_service", "providers.local.model", None),
    ("AC_FS32_LLM_VISION_MODEL", "llm_service", "providers.local.vision_model", None),
    ("AC_FS32_CLOUD_BASE_URL", "llm_service", "providers.cloud.base_url", None),
    ("AC_FS32_CLOUD_API_KEY", "llm_service", "providers.cloud.api_key", None),
    ("AC_FS32_CLOUD_MODEL", "llm_service", "providers.cloud.model", None),
    # --- voice_recognition.json ---
    ("AC_FS32_ASR_PROVIDER", "voice_recognition", "provider", None),
    ("AC_FS32_ASR_MODEL_SIZE", "voice_recognition", "model_size", None),
    ("AC_FS32_ASR_DEVICE", "voice_recognition", "device", None),
    # --- text_to_speech.json ---
    ("AC_FS32_TTS_ENGINE", "text_to_speech", "engine", None),
    # --- wakeup_word.json ---
    ("AC_FS32_WAKEUP_WORDS", "wakeup_word", "wakeup_word", "_parse_comma_list"),
]


def _parse_env_file(env_path: Path) -> Dict[str, str]:
    '''
    :brief 解析 .env 文件
    :param env_path: .env 文件路径
    :return 键值对字典（跳过注释和空行）
    '''
    result = {}
    with open(env_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if '=' not in line:
                continue
            key, _, value = line.partition('=')
            key = key.strip()
            value = value.strip()
            # 去除引号包裹
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                value = value[1:-1]
            if key:
                result[key] = value
    return result


def _parse_platform(value: str) -> int:
    '''
    :brief 将平台名称转换为整数
    '''
    normalized = value.lower().strip()
    if normalized == "dog":
        logger.warning("AC_FS32_PLATFORM=dog 已归档，自动回退到 car")
        normalized = "car"
    mapping = {"test": 0, "car": 1}
    return mapping.get(normalized, 0)


def _parse_bool(value: str) -> bool:
    '''
    :brief 解析布尔值
    '''
    return value.lower().strip() in ("true", "1", "yes", "on")


def _parse_int(value: str) -> int:
    '''
    :brief 解析整数
    '''
    try:
        return int(value.strip())
    except ValueError:
        return 0


def _parse_upper(value: str) -> str:
    '''
    :brief 转为大写
    '''
    return value.strip().upper()


def _parse_comma_list(value: str) -> list:
    '''
    :brief 逗号分隔字符串转列表
    '''
    return [item.strip() for item in value.split(',') if item.strip()]


_TRANSFORMS = {
    "_parse_platform": _parse_platform,
    "_parse_bool": _parse_bool,
    "_parse_int": _parse_int,
    "_parse_upper": _parse_upper,
    "_parse_comma_list": _parse_comma_list,
}


def _set_nested(data: Dict[str, Any], path: str, value: Any) -> None:
    '''
    :brief 按点分路径设置嵌套字典值
    :param data: 目标字典
    :param path: 点分路径，如 "providers.aliyun.api_key"
    :param value: 要设置的值
    '''
    keys = path.split('.')
    current = data
    for key in keys[:-1]:
        if key not in current or not isinstance(current[key], dict):
            current[key] = {}
        current = current[key]
    current[keys[-1]] = value


def _save_config(config_path: Path, name: str, data: Dict[str, Any]) -> None:
    '''
    :brief 原子写入配置文件
    :param config_path: 配置目录
    :param name: 配置名（不含 .json）
    :param data: 完整配置数据（含 _meta）
    '''
    file_path = config_path / f"{name}.json"
    tmp_fd, tmp_path = tempfile.mkstemp(dir=str(config_path), suffix='.tmp')
    try:
        with os.fdopen(tmp_fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, str(file_path))
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def run_env_bootstrap(config_path: Path, project_root: Path) -> bool:
    '''
    :brief 执行 .env 引导
    :desc 读取 .env 文件或 os.environ 中的 AC_FS32_* 变量，将配置写入 config/ 下的 JSON 文件。
          如果 system.json 中已标记 env_imported=true 则跳过。
          优先级：os.environ > .env 文件（环境变量覆盖 .env）
    :param config_path: config/ 目录路径
    :param project_root: 项目根目录
    :return True 表示执行了导入，False 表示跳过
    '''
    # 检查是否已导入
    system_file = config_path / "system.json"
    if system_file.exists():
        try:
            with open(system_file, 'r', encoding='utf-8') as f:
                system_config = json.load(f)
            if system_config.get("env_imported", False):
                logger.debug("[EnvBootstrap] 已标记 env_imported，跳过 .env 导入")
                return False
        except Exception as e:
            logger.debug(f"[EnvCheck] 环境检查异常: {e}")

    # 收集环境变量：.env 文件为基础，os.environ 覆盖
    env_vars: Dict[str, str] = {}

    env_file = project_root / ".env"
    if env_file.exists():
        env_vars.update(_parse_env_file(env_file))
        logger.info("[EnvBootstrap] 检测到 .env 文件")

    # os.environ 中的 AC_FS32_* 变量覆盖 .env（Docker 场景）
    for key, value in os.environ.items():
        if key.startswith("AC_FS32_"):
            env_vars[key] = value

    if not env_vars:
        logger.debug("[EnvBootstrap] 未找到 AC_FS32_* 环境变量，跳过导入")
        return False

    logger.info("[EnvBootstrap] 开始首次配置导入...")

    # 按配置文件分组修改
    config_updates: Dict[str, Dict[str, Any]] = {}

    for env_var, config_name, json_path, transform in _ENV_MAPPINGS:
        value = env_vars.get(env_var)
        if value is None or value == "":
            continue

        # 应用类型转换
        if transform and transform in _TRANSFORMS:
            value = _TRANSFORMS[transform](value)

        if config_name not in config_updates:
            config_updates[config_name] = {}
        config_updates[config_name][json_path] = value

    # 写入各配置文件
    imported_count = 0
    for config_name, updates in config_updates.items():
        config_file = config_path / f"{config_name}.json"
        if config_file.exists():
            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
        else:
            config_data = {}

        for json_path, value in updates.items():
            _set_nested(config_data, json_path, value)
            imported_count += 1
            logger.info(f"[EnvBootstrap] {config_name}.{json_path} = {_mask_sensitive(json_path, value)}")

        _save_config(config_path, config_name, config_data)

    # 标记已导入
    if system_file.exists():
        with open(system_file, 'r', encoding='utf-8') as f:
            system_data = json.load(f)
    else:
        system_data = {}
    system_data["env_imported"] = True
    _save_config(config_path, "system", system_data)

    logger.info(f"[EnvBootstrap] 首次配置导入完成，共写入 {imported_count} 项。后续请直接编辑 config/*.json")
    return True


def _mask_sensitive(json_path: str, value: Any) -> str:
    '''
    :brief 对敏感字段脱敏显示
    '''
    if "api_key" in json_path and isinstance(value, str) and len(value) > 8:
        return value[:4] + "****" + value[-4:]
    return str(value)
