'''
:brief 密码哈希工具
:desc 使用 bcrypt 进行密码哈希与验证，替代 passlib 以兼容 bcrypt 4.x/5.x。

:author AC_FS32
:date 2026/03/22
:version 1.0.0
:history
    1.0.0 - 2026/03/22
        :brief 替代 passlib，直接使用 bcrypt 库
'''

import bcrypt


def hash_password(password: str, rounds: int = 12) -> str:
    '''
    :brief 哈希密码
    :param password: 明文密码（自动截断至 72 字节以符合 bcrypt 限制）
    :param rounds: bcrypt cost factor
    :return: bcrypt 哈希字符串
    '''
    pwd_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt(rounds=rounds)
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    '''
    :brief 验证密码
    :param password: 明文密码
    :param password_hash: bcrypt 哈希
    :return: 是否匹配
    '''
    try:
        pwd_bytes = password.encode("utf-8")[:72]
        hash_bytes = password_hash.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except Exception:
        return False
