"""gen_gap_scan · 缺口账补代再扫。

红态（半跳）特许的修复路径：先扫出缺几代、落缺口账，再按缺口单同票补代，
补完再扫直到门闸转绿。同票只动了客机档、缺口单却已落下这种拧花，也由这里收口。
另含：清残（回滚半写到证顶旧代）、抽证（模拟证被抽走，再必须红）、
gen_pin_torn 半写种子（只改一处、不写证，模拟进程在半格被杀）。
"""
from __future__ import annotations

from app.db import connect, 锁连, rows
from app.modules.迁程世代钉.mig_gen_gate import (
    加代_缺口无,
    加代_无残可清,
    加代_无证,
    加代_无迁程,
    页字节,
    门闸,
)


def _缺口号(con) -> str:
    n = con.execute("SELECT COUNT(*) AS c FROM 缺口账").fetchone()["c"] + 1
    return f"缺{n:03d}"


def 扫缺口(程号: str) -> dict:
    """扫门闸：绿则无单；红则把证顶代+1 … 眉代-1 每代落一张缺口单。"""
    con = connect()
    闸 = 门闸(con, 程号)
    if 闸["态"] == "无":
        con.close()
        return {"ok": False, "err": 加代_无迁程}
    if 闸["亮"]:
        con.close()
        return {"ok": True, "程号": 程号, "缺口": [], "闸": 闸}

    眉代 = 闸["世代"]
    证顶 = int(闸["证顶代"])
    缺代 = list(range(证顶 + 1, 眉代 + 1))
    for 代 in 缺代:
        con.execute(
            "INSERT OR IGNORE INTO 缺口账(号,程号,缺口代,态) VALUES (?,?,?,?)",
            (_缺口号(con), 程号, 代, "待补"),
        )
    con.commit()
    单 = rows(con, "SELECT * FROM 缺口账 WHERE 程号=? ORDER BY 缺口代", (程号,))
    con.close()
    return {"ok": True, "程号": 程号, "缺口": 缺代, "单": 单, "闸": 闸}


def 补代再扫(程号: str) -> dict:
    """取最早一张待补缺口单，同票补齐五站与证，再扫；返回最终门闸。

    半写有两种形：眉没跳（只客机档跳）走清残；眉已跳而证缺，走本函数——
    证的旧代取证顶代，五站一律拉到缺口代，不拿眉现值当旧代。
    """
    con = connect()
    单 = rows(
        con,
        "SELECT * FROM 缺口账 WHERE 程号=? AND 态='待补' ORDER BY 缺口代 LIMIT 1",
        (程号,),
    )
    if not 单:
        闸 = 门闸(con, 程号)
        con.close()
        return {"ok": False, "err": 加代_缺口无, "闸": 闸}
    目标代 = int(单[0]["缺口代"])
    证顶 = int(门闸(con, 程号)["证顶代"])
    机号 = rows(con, "SELECT 机号 FROM 迁程条 WHERE 程号=?", (程号,))[0]["机号"]
    con.close()

    con = 锁连()
    try:
        证号 = "证%03d" % (con.execute("SELECT COUNT(*) AS c FROM 加代证").fetchone()["c"] + 1)
        # 五站一律对齐缺口代；证记的是证顶代→缺口代这一跃
        con.execute("UPDATE 迁程条 SET 世代=? WHERE 程号=?", (目标代, 程号))
        con.execute("UPDATE 客机档 SET 世代=? WHERE 机号=?", (目标代, 机号))
        con.execute("UPDATE 预拷流水 SET 世代=? WHERE 程号=?", (目标代, 程号))
        con.execute(
            "UPDATE 页差帘 SET 世代=?, 字节估=差数*? WHERE 程号=?",
            (目标代, 页字节, 程号),
        )
        con.execute(
            "INSERT OR REPLACE INTO 元(键,值) VALUES (?,?)",
            (f"核代位:{程号}", str(目标代)),
        )
        con.execute(
            "INSERT OR IGNORE INTO 加代证(证号,程号,旧代,新代) VALUES (?,?,?,?)",
            (证号, 程号, 证顶, 目标代),
        )
        con.execute("UPDATE 缺口账 SET 态='已补' WHERE 程号=? AND 缺口代=?", (程号, 目标代))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

    con = connect()
    余 = rows(con, "SELECT * FROM 缺口账 WHERE 程号=? AND 态='待补' ORDER BY 缺口代", (程号,))
    闸 = 门闸(con, 程号)
    con.close()
    return {
        "ok": True,
        "程号": 程号,
        "补到代": 目标代,
        "证号": 证号,
        "余缺口": [int(d["缺口代"]) for d in 余],
        "闸": 闸,
    }


def 清残(程号: str) -> dict:
    """半写残留回滚：五站全部退回证顶旧代，流水世代不许停在新代。证一张不删。"""
    con = connect()
    闸 = 门闸(con, 程号)
    if 闸["态"] == "无":
        con.close()
        return {"ok": False, "err": 加代_无迁程}
    if 闸["亮"]:
        con.close()
        return {"ok": False, "err": 加代_无残可清, "闸": 闸}
    旧代 = int(闸["证顶代"])
    机 = rows(con, "SELECT 机号 FROM 迁程条 WHERE 程号=?", (程号,))[0]
    con.close()

    con = 锁连()
    try:
        con.execute("UPDATE 迁程条 SET 世代=? WHERE 程号=?", (旧代, 程号))
        con.execute("UPDATE 客机档 SET 世代=? WHERE 机号=?", (旧代, 机["机号"]))
        con.execute("UPDATE 预拷流水 SET 世代=? WHERE 程号=?", (旧代, 程号))
        con.execute(
            "UPDATE 页差帘 SET 世代=?, 字节估=差数*? WHERE 程号=?",
            (旧代, 页字节, 程号),
        )
        con.execute("INSERT OR REPLACE INTO 元(键,值) VALUES (?,?)", (f"核代位:{程号}", str(旧代)))
        con.execute("DELETE FROM 缺口账 WHERE 程号=?", (程号,))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    con = connect()
    闸2 = 门闸(con, 程号)
    con.close()
    return {"ok": True, "程号": 程号, "退回代": 旧代, "闸": 闸2}


def 抽加代证(程号: str, 新代: int | None = None) -> dict:
    """抽走一张加代证（默认抽最新一张）。抽完门闸必须红：无证不亮。"""
    con = connect()
    证 = rows(
        con,
        "SELECT * FROM 加代证 WHERE 程号=? ORDER BY 新代 DESC LIMIT 1",
        (程号,),
    ) if 新代 is None else rows(
        con,
        "SELECT * FROM 加代证 WHERE 程号=? AND 新代=?",
        (程号, 新代),
    )
    if not 证:
        con.close()
        return {"ok": False, "err": 加代_无证}
    证 = 证[0]
    con.execute("DELETE FROM 加代证 WHERE 证号=?", (证["证号"],))
    con.commit()
    闸 = 门闸(con, 程号)
    con.close()
    return {"ok": True, "抽证号": 证["证号"], "程号": 程号, "闸": 闸}


def 半写加代(程号: str, 目标代: int, 只改: str = "客机档") -> dict:
    """gen_pin_torn 种子：只改一处、不写证、不碰其余四站，模拟半格处进程被杀。

    只改可选：客机档 / 预拷流水 / 迁程眉 / 页差帘 / 迁成核。
    """
    con = connect()
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    if not 程:
        con.close()
        return {"ok": False, "err": 加代_无迁程}
    机号 = 程[0]["机号"]
    if 只改 == "客机档":
        con.execute("UPDATE 客机档 SET 世代=? WHERE 机号=?", (目标代, 机号))
    elif 只改 == "预拷流水":
        con.execute("UPDATE 预拷流水 SET 世代=? WHERE 程号=?", (目标代, 程号))
    elif 只改 == "迁程眉":
        con.execute("UPDATE 迁程条 SET 世代=? WHERE 程号=?", (目标代, 程号))
    elif 只改 == "页差帘":
        con.execute("UPDATE 页差帘 SET 世代=? WHERE 程号=?", (目标代, 程号))
    elif 只改 == "迁成核":
        con.execute("INSERT OR REPLACE INTO 元(键,值) VALUES (?,?)", (f"核代位:{程号}", str(目标代)))
    else:
        con.close()
        return {"ok": False, "err": "加代-半写靶不明"}
    # 进程在此被杀：无 commit 之后的任何同票动作，无加代证
    con.commit()
    闸 = 门闸(con, 程号)
    con.close()
    return {"ok": True, "半写": 只改, "程号": 程号, "目标代": 目标代, "闸": 闸}
