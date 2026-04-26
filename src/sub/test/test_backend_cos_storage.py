'''
:brief COS 存储管理器单元测试
:desc 覆盖 disabled fallback、URL 生成、checksum 验证。

:author AC_FS32
:date 2026/03/24
:version 1.0.0
:history
    1.0.0 - 2026/03/24
        :brief Initial creation
'''

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# 确保项目根在 sys.path 中
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

from backend.mapping.cos_storage import CosArtifactStorage, get_cos_storage


# ── fixtures ─────────────────────────────────────────────────


@pytest.fixture
def disabled_config(tmp_path):
    '''
    :brief 创建 disabled COS 配置文件
    '''
    cfg = {
        "_meta": {"version": "1.2.0"},
        "cos": {
            "enabled": False,
            "provider": "tencent",
            "secret_id": "",
            "secret_key": "",
            "bucket": "ac-fs32-artifacts",
            "region": "ap-guangzhou",
            "endpoint": "",
        },
    }
    p = tmp_path / "cloud_api.json"
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


@pytest.fixture
def enabled_config(tmp_path):
    '''
    :brief 创建 enabled COS 配置文件（真实 SDK 可能不可用，用 mock）
    '''
    cfg = {
        "_meta": {"version": "1.2.0"},
        "cos": {
            "enabled": True,
            "provider": "tencent",
            "secret_id": "test-secret-id",
            "secret_key": "test-secret-key",
            "bucket": "ac-fs32-artifacts",
            "region": "ap-guangzhou",
            "endpoint": "",
        },
    }
    p = tmp_path / "cloud_api.json"
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return str(p)


@pytest.fixture
def local_artifacts_dir(tmp_path):
    '''
    :brief 提供本地产物目录并写入测试文件
    '''
    artifacts_dir = tmp_path / "data" / "artifacts"
    artifacts_dir.mkdir(parents=True)
    return artifacts_dir


# ── disabled fallback 测试 ───────────────────────────────────


class TestDisabledFallback:
    '''
    :brief COS disabled 时回退到本地文件存储
    '''

    def test_disabled_returns_local_upload_url(self, disabled_config):
        storage = CosArtifactStorage(config_path=disabled_config)
        assert not storage.enabled
        result = storage.generate_upload_url("test-artifact-001")
        assert result["storage"] == "local"
        assert result["cos_key"] is None
        assert "file://" in result["url"]
        assert result["expires_in"] == 3600

    def test_disabled_returns_local_download_url(self, disabled_config):
        storage = CosArtifactStorage(config_path=disabled_config)
        result = storage.generate_download_url("test-artifact-002")
        assert result["storage"] == "local"
        assert "file://" in result["url"]

    def test_disabled_delete_nonexistent(self, disabled_config, local_artifacts_dir):
        storage = CosArtifactStorage(config_path=disabled_config)
        result = storage.delete_artifact("nonexistent-id")
        assert result is False

    def test_disabled_delete_existing(self, disabled_config, tmp_path):
        # 创建本地文件
        artifacts_dir = tmp_path / "data" / "artifacts"
        artifacts_dir.mkdir(parents=True)
        test_file = artifacts_dir / "test-artifact-003"
        test_file.write_bytes(b"test data")

        # 将存储路径指向 tmp_path 下的 data/artifacts
        with patch("backend.mapping.cos_storage._LOCAL_ARTIFACTS_DIR", artifacts_dir):
            storage = CosArtifactStorage(config_path=disabled_config)
            result = storage.delete_artifact("test-artifact-003")
            assert result is True
            assert not test_file.exists()

    def test_disabled_verify_nonexistent(self, disabled_config):
        storage = CosArtifactStorage(config_path=disabled_config)
        result = storage.verify_checksum("nonexistent-id", "abc123")
        assert result["verified"] is False
        assert result["storage"] == "local"
        assert "文件不存在" in result.get("error", "")

    def test_disabled_verify_existing(self, disabled_config, tmp_path):
        artifacts_dir = tmp_path / "data" / "artifacts"
        artifacts_dir.mkdir(parents=True)
        content = b"hello cos storage"
        sha256 = hashlib.sha256(content).hexdigest()
        test_file = artifacts_dir / "test-artifact-004"
        test_file.write_bytes(content)

        with patch("backend.mapping.cos_storage._LOCAL_ARTIFACTS_DIR", artifacts_dir):
            storage = CosArtifactStorage(config_path=disabled_config)
            result = storage.verify_checksum("test-artifact-004", sha256)
            assert result["verified"] is True
            assert result["actual"] == sha256

    def test_disabled_verify_mismatch(self, disabled_config, tmp_path):
        artifacts_dir = tmp_path / "data" / "artifacts"
        artifacts_dir.mkdir(parents=True)
        test_file = artifacts_dir / "test-artifact-005"
        test_file.write_bytes(b"data")

        with patch("backend.mapping.cos_storage._LOCAL_ARTIFACTS_DIR", artifacts_dir):
            storage = CosArtifactStorage(config_path=disabled_config)
            result = storage.verify_checksum("test-artifact-005", "wrong_checksum")
            assert result["verified"] is False


# ── URL 生成测试（COS enabled, mock SDK）──────────────────────


class TestCosUrlGeneration:
    '''
    :brief COS enabled 时使用 SDK 生成预签名 URL
    '''

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_upload_url_cos_enabled(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {
            "bucket": "ac-fs32-artifacts",
            "region": "ap-guangzhou",
        }
        mock_client = MagicMock()
        mock_client.get_presigned_url.return_value = (
            "https://ac-fs32-artifacts.cos.ap-guangzhou.myqcloud.com/"
            "artifacts/test-001?signed=abc"
        )
        storage._client = mock_client

        result = storage.generate_upload_url("test-001", content_type="image/png", expires=600)

        assert result["storage"] == "cos"
        assert result["cos_key"] == "artifacts/test-001"
        assert result["expires_in"] == 600
        assert "cos.ap-guangzhou.myqcloud.com" in result["url"]
        mock_client.get_presigned_url.assert_called_once_with(
            Method="PUT",
            Bucket="ac-fs32-artifacts",
            Key="artifacts/test-001",
            Expired=600,
            Params={"Content-Type": "image/png"},
        )

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_download_url_cos_enabled(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {"bucket": "ac-fs32-artifacts", "region": "ap-guangzhou"}
        mock_client = MagicMock()
        mock_client.get_presigned_url.return_value = (
            "https://ac-fs32-artifacts.cos.ap-guangzhou.myqcloud.com/"
            "artifacts/test-002?signed=xyz"
        )
        storage._client = mock_client

        result = storage.generate_download_url("test-002", expires=1800)

        assert result["storage"] == "cos"
        assert result["cos_key"] == "artifacts/test-002"
        assert result["expires_in"] == 1800
        mock_client.get_presigned_url.assert_called_once_with(
            Method="GET",
            Bucket="ac-fs32-artifacts",
            Key="artifacts/test-002",
            Expired=1800,
        )

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_upload_url_sdk_failure_falls_back(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {"bucket": "ac-fs32-artifacts", "region": "ap-guangzhou"}
        mock_client = MagicMock()
        mock_client.get_presigned_url.side_effect = Exception("SDK error")
        storage._client = mock_client

        result = storage.generate_upload_url("test-003")

        # SDK 失败应回退到 local
        assert result["storage"] == "local"
        assert "file://" in result["url"]


# ── checksum 校验测试（COS enabled, mock SDK）─────────────────


class TestCosChecksumVerification:
    '''
    :brief COS enabled 时通过 HEAD 对象获取 ETag 校验
    '''

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_verify_checksum_match(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {"bucket": "ac-fs32-artifacts", "region": "ap-guangzhou"}
        mock_client = MagicMock()
        mock_client.head_object.return_value = {"ETag": '"abc123def456"'}
        storage._client = mock_client

        result = storage.verify_checksum("test-artifact", "abc123def456")

        assert result["verified"] is True
        assert result["actual"] == "abc123def456"
        assert result["storage"] == "cos"

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_verify_checksum_mismatch(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {"bucket": "ac-fs32-artifacts", "region": "ap-guangzhou"}
        mock_client = MagicMock()
        mock_client.head_object.return_value = {"ETag": '"different_hash"'}
        storage._client = mock_client

        result = storage.verify_checksum("test-artifact", "expected_hash")

        assert result["verified"] is False

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_verify_checksum_sdk_error(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {"bucket": "ac-fs32-artifacts", "region": "ap-guangzhou"}
        mock_client = MagicMock()
        mock_client.head_object.side_effect = Exception("COS 404")
        storage._client = mock_client

        result = storage.verify_checksum("test-artifact", "abc123")

        assert result["verified"] is False
        assert "error" in result


# ── 删除测试（COS enabled, mock SDK）─────────────────────────


class TestCosDelete:
    '''
    :brief COS enabled 时调用 SDK 删除对象
    '''

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_delete_success(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {"bucket": "ac-fs32-artifacts", "region": "ap-guangzhou"}
        mock_client = MagicMock()
        storage._client = mock_client

        result = storage.delete_artifact("test-artifact")

        assert result is True
        mock_client.delete_object.assert_called_once_with(
            Bucket="ac-fs32-artifacts",
            Key="artifacts/test-artifact",
        )

    @patch("backend.mapping.cos_storage.CosArtifactStorage._load_config")
    def test_delete_failure(self, mock_load):
        storage = CosArtifactStorage.__new__(CosArtifactStorage)
        storage._enabled = True
        storage._cos_config = {"bucket": "ac-fs32-artifacts", "region": "ap-guangzhou"}
        mock_client = MagicMock()
        mock_client.delete_object.side_effect = Exception("permission denied")
        storage._client = mock_client

        result = storage.delete_artifact("test-artifact")
        assert result is False


# ── 单例测试 ─────────────────────────────────────────────────


class TestSingleton:
    '''
    :brief 验证 get_cos_storage 单例行为
    '''

    def test_singleton_returns_same_instance(self, disabled_config):
        # 重置全局单例
        import backend.mapping.cos_storage as mod
        mod._cos_storage = None

        s1 = get_cos_storage()
        s2 = get_cos_storage()
        assert s1 is s2

        # 清理
        mod._cos_storage = None
