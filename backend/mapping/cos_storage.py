'''
:brief COS 对象存储管理
:desc 封装腾讯云 COS 预签名 URL 生成、校验和删除。
     COS disabled 时回退到本地 data/artifacts/ 文件存储。

:author AC_FS32
:date 2026/03/24
:version 1.0.0
:history
    1.0.0 - 2026/03/24
        :brief Initial creation
'''

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# 项目根目录（backend/mapping/ -> backend/ -> AC_FS32/）
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_CONFIG_PATH = _PROJECT_ROOT / "config" / "cloud_api.json"
_LOCAL_ARTIFACTS_DIR = _PROJECT_ROOT / "data" / "artifacts"


class CosArtifactStorage:
    '''
    :brief 腾讯云 COS 产物存储管理器
    :desc 读取 config/cloud_api.json 的 cos 段配置，
         enabled=true 时使用 COS SDK，否则回退到本地文件系统。
    '''

    def __init__(self, config_path: Optional[str] = None):
        self._config_path = Path(config_path) if config_path else _CONFIG_PATH
        self._cos_config: dict = {}
        self._client = None
        self._enabled = False
        self._load_config()

    def _load_config(self) -> None:
        '''
        :brief 加载 COS 配置并初始化 SDK 客户端
        '''
        try:
            with open(self._config_path, "r", encoding="utf-8") as f:
                all_cfg = json.load(f)
            self._cos_config = all_cfg.get("cos", {})
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning("[COS] 配置加载失败，回退本地存储: %s", e)
            self._cos_config = {}

        self._enabled = self._cos_config.get("enabled", False)

        if not self._enabled:
            logger.info("[COS] COS 未启用，使用本地文件存储")
            return

        secret_id = self._cos_config.get("secret_id", "")
        secret_key = self._cos_config.get("secret_key", "")
        if not secret_id or not secret_key:
            logger.warning("[COS] secret_id/secret_key 为空，回退本地存储")
            self._enabled = False
            return

        try:
            from qcloud_cos import CosConfig, CosS3Client

            endpoint = self._cos_config.get("endpoint", "")
            region = self._cos_config.get("region", "ap-guangzhou")
            config = CosConfig(
                Region=region,
                SecretId=secret_id,
                SecretKey=secret_key,
                Endpoint=endpoint or None,
            )
            self._client = CosS3Client(config)
            logger.info("[COS] COS 客户端已初始化, bucket=%s, region=%s",
                        self._cos_config.get("bucket", ""), region)
        except ImportError:
            logger.error("[COS] 未安装 cos-python-sdk-v5，回退本地存储")
            self._enabled = False
        except Exception as e:
            logger.error("[COS] 客户端初始化失败，回退本地存储: %s", e)
            self._enabled = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def _bucket(self) -> str:
        return self._cos_config.get("bucket", "ac-fs32-artifacts")

    def _cos_key(self, artifact_id: str) -> str:
        '''
        :brief 生成 COS 对象键
        :param artifact_id: 产物 ID
        :return COS key
        '''
        return f"artifacts/{artifact_id}"

    # ── URL 生成 ──────────────────────────────────────────────

    def generate_upload_url(
        self,
        artifact_id: str,
        content_type: str = "application/octet-stream",
        expires: int = 3600,
    ) -> dict:
        '''
        :brief 生成预签名上传 URL
        :param artifact_id: 产物 ID
        :param content_type: 内容类型
        :param expires: 有效期（秒）
        :return dict 包含 url, cos_key, expires_in, storage
        '''
        if not self._enabled:
            return self._local_upload_url(artifact_id, expires)

        cos_key = self._cos_key(artifact_id)
        try:
            url = self._client.get_presigned_url(
                Method="PUT",
                Bucket=self._bucket,
                Key=cos_key,
                Expired=expires,
                Params={"Content-Type": content_type},
            )
            return {
                "url": url,
                "cos_key": cos_key,
                "expires_in": expires,
                "storage": "cos",
            }
        except Exception as e:
            logger.error("[COS] 生成上传 URL 失败: %s", e)
            return self._local_upload_url(artifact_id, expires)

    def generate_download_url(
        self,
        artifact_id: str,
        expires: int = 3600,
    ) -> dict:
        '''
        :brief 生成预签名下载 URL
        :param artifact_id: 产物 ID
        :param expires: 有效期（秒）
        :return dict 包含 url, cos_key, expires_in, storage
        '''
        if not self._enabled:
            return self._local_download_url(artifact_id, expires)

        cos_key = self._cos_key(artifact_id)
        try:
            url = self._client.get_presigned_url(
                Method="GET",
                Bucket=self._bucket,
                Key=cos_key,
                Expired=expires,
            )
            return {
                "url": url,
                "cos_key": cos_key,
                "expires_in": expires,
                "storage": "cos",
            }
        except Exception as e:
            logger.error("[COS] 生成下载 URL 失败: %s", e)
            return self._local_download_url(artifact_id, expires)

    # ── 校验 ─────────────────────────────────────────────────

    def verify_checksum(
        self,
        artifact_id: str,
        expected_checksum: str,
    ) -> dict:
        '''
        :brief 校验产物完整性（COS: HEAD 对象取 ETag；本地: SHA256）
        :param artifact_id: 产物 ID
        :param expected_checksum: 期望的校验和
        :return dict 包含 verified(bool), expected, actual, storage
        '''
        if not self._enabled:
            return self._local_verify_checksum(artifact_id, expected_checksum)

        cos_key = self._cos_key(artifact_id)
        try:
            response = self._client.head_object(
                Bucket=self._bucket,
                Key=cos_key,
            )
            # COS ETag 格式: "md5hex"
            etag = response.get("ETag", "").strip('"')
            verified = etag.lower() == expected_checksum.lower()
            return {
                "verified": verified,
                "expected": expected_checksum,
                "actual": etag,
                "storage": "cos",
            }
        except Exception as e:
            logger.error("[COS] 校验失败: %s", e)
            return {
                "verified": False,
                "expected": expected_checksum,
                "actual": "",
                "storage": "cos",
                "error": str(e),
            }

    # ── 删除 ─────────────────────────────────────────────────

    def delete_artifact(self, artifact_id: str) -> bool:
        '''
        :brief 删除 COS 对象或本地文件
        :param artifact_id: 产物 ID
        :return 是否成功
        '''
        if not self._enabled:
            return self._local_delete(artifact_id)

        cos_key = self._cos_key(artifact_id)
        try:
            self._client.delete_object(
                Bucket=self._bucket,
                Key=cos_key,
            )
            logger.info("[COS] 已删除: %s", cos_key)
            return True
        except Exception as e:
            logger.error("[COS] 删除失败: %s", e)
            return False

    # ── 本地回退 ──────────────────────────────────────────────

    def _ensure_local_dir(self) -> Path:
        _LOCAL_ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        return _LOCAL_ARTIFACTS_DIR

    def _local_upload_url(self, artifact_id: str, expires: int) -> dict:
        '''
        :brief 本地模式：生成文件写入指引（非真实 URL）
        '''
        self._ensure_local_dir()
        local_path = _LOCAL_ARTIFACTS_DIR / artifact_id
        return {
            "url": f"file://{local_path}",
            "cos_key": None,
            "expires_in": expires,
            "storage": "local",
            "local_path": str(local_path),
        }

    def _local_download_url(self, artifact_id: str, expires: int) -> dict:
        local_path = _LOCAL_ARTIFACTS_DIR / artifact_id
        return {
            "url": f"file://{local_path}",
            "cos_key": None,
            "expires_in": expires,
            "storage": "local",
            "local_path": str(local_path),
        }

    def _local_verify_checksum(self, artifact_id: str, expected_checksum: str) -> dict:
        local_path = _LOCAL_ARTIFACTS_DIR / artifact_id
        if not local_path.exists():
            return {
                "verified": False,
                "expected": expected_checksum,
                "actual": "",
                "storage": "local",
                "error": "文件不存在",
            }
        sha256 = hashlib.sha256()
        with open(local_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        actual = sha256.hexdigest()
        return {
            "verified": actual.lower() == expected_checksum.lower(),
            "expected": expected_checksum,
            "actual": actual,
            "storage": "local",
        }

    def _local_delete(self, artifact_id: str) -> bool:
        local_path = _LOCAL_ARTIFACTS_DIR / artifact_id
        if local_path.exists():
            local_path.unlink()
            logger.info("[COS] 本地文件已删除: %s", local_path)
            return True
        return False


# 模块级单例
_cos_storage: Optional[CosArtifactStorage] = None


def get_cos_storage() -> CosArtifactStorage:
    '''
    :brief 获取 COS 存储单例
    '''
    global _cos_storage
    if _cos_storage is None:
        _cos_storage = CosArtifactStorage()
    return _cos_storage
