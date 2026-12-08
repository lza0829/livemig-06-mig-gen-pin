"""gen_same_tx · 世代推进走同票提交。

一个事务里同时推进五站并落加代证；不许档和流水各改各的。
BEGIN IMMEDIATE 拿写锁 + 证表 UNIQUE(程号,新代) 双保险，真双线程对撞只收一笔。
"""
from __future__ import annotations

import sqlite3

from app.db import connect, 锁连, rows
from app.modules.迁程世代钉.mig_gen_gate import (
    加代_对撞,
    加代_新代不进,
    加代_无迁程,
    页字节,
    门闸,
)


def _证号(con) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 加代证").fetchone()["c"] + 1
    return f"证{n:03d}"


def 置钉(程号: str, 旧代: int, 新代: int) -> dict:
    """gen_pin_ok：旧代等待加。钉在元表，同票提交时按钉核对并拔钉。"""
    con = connect()
    if not rows(con, "SELECT 1 FROM 迁程条 WHERE 程号=?", (程号,)):
        con.close()
        return {"ok": False, "err": 加代_无迁程}
    con.execute(
        "INSERT OR REPLACE INTO 元(键,值) VALUES (?,?)",
        (f"加代钉:{程号}", f"{旧代}->{新代}"),
    )
    con.commit()
    con.close()
    return {"ok": True, "程号": 程号, "旧代": 旧代, "新代": 新代}


def 读钉(程号: str) -> dict | None:
    con = connect()
    r = con.execute("SELECT 值 FROM 元 WHERE 键=?", (f"加代钉:{程号}",)).fetchone()
    con.close()
    if not r:
        return None
    旧, 新 = r["值"].split("->")
    return {"程号": 程号, "旧代": int(旧), "新代": int(新)}


def 同票内核(程号: str, 新代: int, 校钉: bool = True) -> dict:
    """五站+加代证一笔同票。不看门闸颜色（红态补代复用），但钉仍须对得上。"""
    con = 锁连()
    try:
        程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
        if not 程:
            con.rollback()
            return {"ok": False, "err": 加代_无迁程}
        程 = 程[0]
        旧代 = int(程["世代"])

        if 校钉:
            r = con.execute("SELECT 值 FROM 元 WHERE 键=?", (f"加代钉:{程号}",)).fetchone()
            if r is not None:
                钉旧, 钉新 = r["值"].split("->")
                if int(钉旧) != 旧代 or int(钉新) != 新代:
                    con.rollback()
                    return {
                        "ok": False,
                        "err": f"加代-钉失:钉{钉旧}->{钉新}对不上{旧代}->{新代}",
                    }

        # 证表唯一约束先于代际单调性检查：真双线程对撞时，后到者拿到的是
        # 「加代-对撞」而不是被代差掩盖成「新代不进」
        if rows(con, "SELECT 1 FROM 加代证 WHERE 程号=? AND 新代=?", (程号, 新代)):
            con.rollback()
            return {"ok": False, "err": 加代_对撞, "新代": 新代}
        if 新代 <= 旧代:
            con.rollback()
            return {"ok": False, "err": 加代_新代不进, "旧代": 旧代, "新代": 新代}

        机号 = 程["机号"]
        证号 = _证号(con)

        # —— 同票五站，一笔事务，缺一不提交 ——
        con.execute("UPDATE 迁程条 SET 世代=? WHERE 程号=? AND 世代=?", (新代, 程号, 旧代))
        con.execute("UPDATE 客机档 SET 世代=? WHERE 机号=?", (新代, 机号))
        con.execute("UPDATE 预拷流水 SET 世代=? WHERE 程号=?", (新代, 程号))
        con.execute(
            "UPDATE 页差帘 SET 世代=?, 字节估=差数*? WHERE 程号=?",
            (新代, 页字节, 程号),
        )
        con.execute(
            "INSERT OR REPLACE INTO 元(键,值) VALUES (?,?)",
            (f"核代位:{程号}", str(新代)),
        )
        try:
            con.execute(
                "INSERT INTO 加代证(证号,程号,旧代,新代) VALUES (?,?,?,?)",
                (证号, 程号, 旧代, 新代),
            )
        except sqlite3.IntegrityError:
            # 真双线程对撞：UNIQUE(程号,新代) 只收一笔，另一笔失败闭
            con.rollback()
            return {"ok": False, "err": 加代_对撞, "新代": 新代}
        con.execute("DELETE FROM 元 WHERE 键=?", (f"加代钉:{程号}",))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return {"ok": True, "证号": 证号, "程号": 程号, "旧代": 旧代, "新代": 新代}


def 同票加代(程号: str, 新代: int | None = None) -> dict:
    """绿态才许同票推进；红态先清残或走缺口账补代。"""
    con = connect()
    闸0 = 门闸(con, 程号)
    if 闸0["态"] == "无":
        con.close()
        return {"ok": False, "err": 加代_无迁程}
    if not 闸0["亮"]:
        con.close()
        return {"ok": False, "err": f"加代-门闸红:{';'.join(闸0['原因'])}", "闸": 闸0}
    旧代 = 闸0["世代"]
    if 新代 is None:
        新代 = 旧代 + 1
    con.close()

    果 = 同票内核(程号, 新代)
    if not 果.get("ok"):
        return 果

    # 导出：程号、旧代、新代、证号；旧代新代同屏可见（总览/门闸回读）
    con = connect()
    果["闸"] = 门闸(con, 程号)
    con.close()
    return 果
