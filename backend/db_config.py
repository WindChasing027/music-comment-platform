# -*- coding: utf-8 -*-
"""数据库连接配置（此文件无敏感信息，随仓库提交）

读取优先级：环境变量 DB_* > backend/.env（本地私有配置，不入库）> 内置默认值。
首次部署：复制 .env.example 为 .env，填入你的 MySQL music 账号密码。
"""
import os
from pathlib import Path

_ENV_FILE = Path(__file__).resolve().parent / ".env"


def _read_env_file() -> dict:
    values = {}
    if _ENV_FILE.exists():
        for line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()
    return values


_file_cfg = _read_env_file()


def _get(key: str, default: str = "") -> str:
    return os.environ.get(key) or _file_cfg.get(key, "") or default


DB_HOST = _get("DB_HOST", "127.0.0.1")
DB_USER = _get("DB_USER", "music")
DB_PASSWORD = _get("DB_PASSWORD")
DB_NAME = _get("DB_NAME", "music_comment_db")
