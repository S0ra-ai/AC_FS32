"""
:brief 后端 RBAC 设备级权限测试
:desc 覆盖 admin/operator/viewer 对设备的访问控制

:author AC_FS32
:date 2025/07/10
:version 1.0.0
:history
    1.0.0 - 2025/07/10
        :brief 初始创建
"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

from backend.database.models import Device, User
from backend.auth.permissions import check_device_access, _parse_shared_with


# ---------- _parse_shared_with ----------


def test_parse_shared_with_valid_json():
    """
    :brief 验证正常 JSON 数组解析
    """
    result = _parse_shared_with(json.dumps(["user1", "user2"]))
    assert result == ["user1", "user2"]


def test_parse_shared_with_none():
    """
    :brief 验证 None 输入返回空列表
    """
    assert _parse_shared_with(None) == []


def test_parse_shared_with_empty_string():
    """
    :brief 验证空字符串返回空列表
    """
    assert _parse_shared_with("") == []


def test_parse_shared_with_invalid_json():
    """
    :brief 验证无效 JSON 返回空列表
    """
    assert _parse_shared_with("not-json") == []


# ---------- check_device_access ----------


def _make_user(user_id="u1", role="operator"):
    user = MagicMock(spec=User)
    user.id = user_id
    user.role = role
    return user


def _make_device(device_id="dev1", owner_id=None, shared_with_json=None):
    device = MagicMock(spec=Device)
    device.device_id = device_id
    device.owner_id = owner_id
    device.shared_with_json = shared_with_json
    device.is_online = True
    return device


def _make_db(device):
    db = MagicMock()
    query_mock = MagicMock()
    filter_mock = MagicMock()
    filter_mock.first.return_value = device
    query_mock.filter.return_value = filter_mock
    db.query.return_value = query_mock
    return db


def test_admin_can_access_any_device():
    """
    :brief admin 可以访问任何设备
    """
    user = _make_user(role="admin")
    device = _make_device(owner_id="other_user")
    db = _make_db(device)

    result = check_device_access(user, "dev1", db)
    assert result == device


def test_operator_can_access_owned_device():
    """
    :brief operator 可以访问自己拥有的设备
    """
    user = _make_user(user_id="u1", role="operator")
    device = _make_device(owner_id="u1")
    db = _make_db(device)

    result = check_device_access(user, "dev1", db)
    assert result == device


def test_operator_can_access_shared_device():
    """
    :brief operator 可以访问被共享的设备
    """
    user = _make_user(user_id="u1", role="operator")
    device = _make_device(owner_id="other", shared_with_json=json.dumps(["u1", "u2"]))
    db = _make_db(device)

    result = check_device_access(user, "dev1", db)
    assert result == device


def test_operator_cannot_access_unshared_device():
    """
    :brief operator 无法访问未共享且非自己的设备
    """
    user = _make_user(user_id="u1", role="operator")
    device = _make_device(owner_id="other", shared_with_json=json.dumps(["u2"]))
    db = _make_db(device)

    with pytest.raises(Exception) as exc_info:
        check_device_access(user, "dev1", db)
    assert exc_info.value.status_code == 403


def test_viewer_cannot_send_commands():
    """
    :brief viewer 无法访问需要 operator 权限的设备
    """
    user = _make_user(user_id="u1", role="viewer")
    device = _make_device(owner_id="u1")
    db = _make_db(device)

    with pytest.raises(Exception) as exc_info:
        check_device_access(user, "dev1", db, required_role="operator")
    assert exc_info.value.status_code == 403


def test_device_not_found_returns_404():
    """
    :brief 设备不存在时返回 404
    """
    user = _make_user(role="admin")
    db = MagicMock()
    query_mock = MagicMock()
    filter_mock = MagicMock()
    filter_mock.first.return_value = None
    query_mock.filter.return_value = filter_mock
    db.query.return_value = query_mock

    with pytest.raises(Exception) as exc_info:
        check_device_access(user, "nonexistent", db)
    assert exc_info.value.status_code == 404


def test_viewer_can_access_owned_device_with_viewer_role():
    """
    :brief viewer 可以以 viewer 权限访问自己拥有的设备
    """
    user = _make_user(user_id="u1", role="viewer")
    device = _make_device(owner_id="u1")
    db = _make_db(device)

    result = check_device_access(user, "dev1", db, required_role="viewer")
    assert result == device
