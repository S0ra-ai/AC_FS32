'''
:brief 后端全局配置
:desc 基于 pydantic-settings 的配置管理，从 .env 文件或环境变量加载。
     涵盖数据库、JWT 认证、MQTT 通信、LLM 服务及 CORS 策略。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    '''
    :brief 应用配置项
    :desc 所有字段均可通过环境变量或 .env 文件覆盖，字段名不区分大小写。
    '''

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── 数据库 ──
    DATABASE_URL: str = "sqlite:///./data/ac_fs32.db"

    # ── JWT 认证 ──
    SECRET_KEY: str = "ac_fs32_dev_secret_key_change_in_production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 小时

    # ── MQTT 通信 ──
    MQTT_BROKER: str = "fs.k1d.tech"
    MQTT_PORT: int = 8883
    MQTT_USE_TLS: bool = True
    MQTT_USERNAME: str = ""
    MQTT_PASSWORD: str = ""

    # ── LLM 服务 ──
    LLM_BASE_URL: str = "http://localhost:11434/v1"
    LLM_MODEL: str = "qwen2.5:7b"
    LLM_API_KEY: str = ""

    # ── CORS ──
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "https://fs.k1d.tech",
    ]


settings = Settings()

# ── 安全检查 ──
_INSECURE_DEFAULT_KEY = "ac_fs32_dev_secret_key_change_in_production"

if settings.SECRET_KEY == _INSECURE_DEFAULT_KEY:
    import logging as _logging
    _logger = _logging.getLogger(__name__)
    _logger.warning(
        "\n"
        "╔══════════════════════════════════════════════════════════╗\n"
        "║  ⚠️  WARNING: 正在使用默认 JWT 密钥！                    ║\n"
        "║  这是一个严重的安全隐患！                                ║\n"
        "║  请在 .env 文件中设置 SECRET_KEY 环境变量               ║\n"
        "║  例如: SECRET_KEY=your-random-secret-key-here           ║\n"
        "╚══════════════════════════════════════════════════════════╝"
    )
