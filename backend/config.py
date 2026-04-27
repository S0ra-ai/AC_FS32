'''
:brief 后端全局配置
:desc 基于 pydantic-settings 的配置管理，从 .env 文件或环境变量加载。
     涵盖数据库、JWT 认证、MQTT 通信、LLM 服务及 CORS 策略。
     DEBUG=true 时 MQTT 自动切换到本地 broker。

:author AC_FS32
:date 2026/03/19
:version 1.1.0
:history
    1.1.0 - 2026/03/22
        :brief 添加 DEBUG 字段 + MQTT 开发/生产自动切换
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from pathlib import Path
from typing import List

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 生产 MQTT 默认值（用于自动切换判定）
_PROD_MQTT_BROKER = "fs.k1d.tech"


class Settings(BaseSettings):
    '''
    :brief 应用配置项
    :desc 所有字段均可通过环境变量或 .env 文件覆盖，字段名不区分大小写。
         DEBUG=true 时，若 MQTT_BROKER 仍为生产默认值，则自动切换到 localhost:1883。
    '''

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── 运行模式 ──
    DEBUG: bool = False

    # ── 数据库 ──
    DATABASE_URL: str = "sqlite:///./data/ac_fs32.db"

    # ── JWT 认证 ──
    SECRET_KEY: str = "ac_fs32_dev_secret_key_change_in_production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 小时

    # ── MQTT 通信（默认生产环境） ──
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

    # ── Compute Worker（BE-06）──
    COMPUTE_WORKER_AUTOSTART: bool = False
    COMPUTE_WORKER_POLL_INTERVAL_SECONDS: float = 2.0
    COMPUTE_WORKER_CLAIM_TIMEOUT_SECONDS: int = 900
    COMPUTE_WORKER_ARTIFACT_DIR: str = "data/artifacts"
    COMPUTE_WORKER_SIMULATED_SECONDS: float = 0.0

    @model_validator(mode='after')
    def _auto_dev_mqtt(self) -> 'Settings':
        '''
        :brief DEBUG模式下自动切换到本地 MQTT broker
        :desc 当 DEBUG=true 且 MQTT_BROKER 仍为生产默认值时，
             自动切换到 localhost:1883 (无 TLS)。
             如果用户显式设置了其他 MQTT_BROKER 地址，则保留用户设置。
        '''
        if self.DEBUG and self.MQTT_BROKER == _PROD_MQTT_BROKER:
            self.MQTT_BROKER = "localhost"
            self.MQTT_PORT = 1883
            self.MQTT_USE_TLS = False
        return self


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
