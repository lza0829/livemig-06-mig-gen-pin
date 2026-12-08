from __future__ import annotations

import os
import sqlite3
from pathlib import Path


def data_dir() -> Path:
    return Path(os.environ.get("数据目录", "data-smoke"))


def connect() -> sqlite3.Connection:
    data_dir().mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(data_dir() / "livemig.db")
    con.row_factory = sqlite3.Row
    return con


def 锁连() -> sqlite3.Connection:
    """同票写连接：立即拿写锁，真双线程对撞时在此排队，靠 CAS 只放行一笔。"""
    con = connect()
    con.execute("PRAGMA busy_timeout=5000")
    con.execute("BEGIN IMMEDIATE")
    return con


def rows(con: sqlite3.Connection, sql: str, args=()) -> list[dict]:
    return [dict(r) for r in con.execute(sql, args).fetchall()]
