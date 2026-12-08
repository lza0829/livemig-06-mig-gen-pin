from __future__ import annotations

import os
from pathlib import Path

from app.db import connect, data_dir


DDL = """
CREATE TABLE IF NOT EXISTS 元(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS 客机档(
  机号 TEXT PRIMARY KEY, 名文 TEXT, 内存页估 INTEGER, 态 TEXT, 世代 INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS 迁程条(
  程号 TEXT PRIMARY KEY, 机号 TEXT, 源宿 TEXT, 对端宿 TEXT, 世代 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 预拷流水(
  流水号 TEXT PRIMARY KEY, 程号 TEXT, 轮次 INTEGER, 页数 INTEGER, 字节估 INTEGER, 世代 INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS 脏页环(
  环号 TEXT PRIMARY KEY, 程号 TEXT, 迭代 INTEGER, 脏页数 INTEGER, 收敛 TEXT
);
CREATE TABLE IF NOT EXISTS 切轨窗(
  窗号 TEXT PRIMARY KEY, 程号 TEXT, 停机毫秒 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 认领席(
  席号 TEXT PRIMARY KEY, 程号 TEXT, 对端卷号 TEXT, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 页差帘(
  帘号 TEXT PRIMARY KEY, 程号 TEXT, 源页账 INTEGER, 对端页账 INTEGER, 差数 INTEGER,
  世代 INTEGER NOT NULL DEFAULT 1, 字节估 INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS 加代证(
  证号 TEXT PRIMARY KEY, 程号 TEXT NOT NULL, 旧代 INTEGER NOT NULL, 新代 INTEGER NOT NULL,
  UNIQUE(程号, 新代)
);
CREATE TABLE IF NOT EXISTS 缺口账(
  号 TEXT PRIMARY KEY, 程号 TEXT NOT NULL, 缺口代 INTEGER NOT NULL, 态 TEXT NOT NULL,
  UNIQUE(程号, 缺口代)
);
CREATE TABLE IF NOT EXISTS 空桩名录(名 TEXT PRIMARY KEY);
"""

# 旧库平滑加列：表 -> [(列, 列定义)]
_加列 = {
    "客机档": [("世代", "INTEGER NOT NULL DEFAULT 1")],
    "预拷流水": [("世代", "INTEGER NOT NULL DEFAULT 1")],
    "页差帘": [
        ("世代", "INTEGER NOT NULL DEFAULT 1"),
        ("字节估", "INTEGER NOT NULL DEFAULT 0"),
    ],
}


def 预置目录() -> Path:
    return Path(os.environ.get("预置目录", str(Path(__file__).resolve().parents[2] / "fixtures")))


def 初始化库() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    con = connect()
    con.executescript(DDL)
    # 旧库迁移：缺列则补，并回填旧代数值
    for 表, 列s in _加列.items():
        既有 = {r["name"] for r in con.execute(f"PRAGMA table_info({表})").fetchall()}
        for 列, 定义 in 列s:
            if 列 not in 既有:
                con.execute(f"ALTER TABLE {表} ADD COLUMN {列} {定义}")
    con.execute("UPDATE 页差帘 SET 字节估=差数*4096 WHERE 字节估=0 OR 字节估 IS NULL")
    for name in [
        "预拷半截回滚", "同机幂等开迁", "双程争机互斥", "对端离线拒切", "跨宿架构禁迁",
        "迁程世代钉", "脏页顶格拒追", "追赶超时作废", "页账哈希核", "只读迁程禁改",
        "序轮空洞搁置", "忙点停机拒切", "邻机禁借页", "预拷半截收口", "维护冻迁写",
        "内存页容量钉", "封印拒开迁", "机迁卷位", "悬空对端收口", "预拷切轨热切",
        "入口宿钉闸", "同票迁核",
    ]:
        con.execute("INSERT OR IGNORE INTO 空桩名录(名) VALUES (?)", (name,))
    con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES ('迁面世代','0')")
    con.commit()
    con.close()
