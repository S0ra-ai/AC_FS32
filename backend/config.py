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
    )

    # ── 数据库 ──
    DATABASE_URL: str = "sqlite:///./data/ac_fs32.db"

    # ── JWT 认证 ──
    SECRET_KEY: str = "ac_fs32_dev_secret_key_change_in_production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 小时

    # ── MQTT 通信 ──
    MQTT_BROKER: str = "localhost"
    MQTT_PORT: int = 1883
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
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]


settings = Settings()
