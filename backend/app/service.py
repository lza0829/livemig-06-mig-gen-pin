from __future__ import annotations

import json
from pathlib import Path

from app.db import connect, rows
from app.modules.迁程世代钉 import (
    半写加代,
    同票加代,
    抽加代证,
    扫缺口,
    清残,
    置钉,
    补代再扫,
    门闸,
)
from app.seed import 预置目录, 初始化库


def _next(con, prefix: str, table: str, col: str) -> str:
    n = con.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"] + 1
    return f"{prefix}{n:03d}"


def 总览() -> dict:
    con = connect()
    out = {
        "客机": rows(con, "SELECT * FROM 客机档 ORDER BY 机号"),
        "迁程": rows(con, "SELECT * FROM 迁程条 ORDER BY 程号"),
        "预拷": rows(con, "SELECT * FROM 预拷流水 ORDER BY 流水号"),
        "脏页": rows(con, "SELECT * FROM 脏页环 ORDER BY 环号"),
        "切轨": rows(con, "SELECT * FROM 切轨窗 ORDER BY 窗号"),
        "认领": rows(con, "SELECT * FROM 认领席 ORDER BY 席号"),
        "页差": rows(con, "SELECT * FROM 页差帘 ORDER BY 帘号"),
        "加代证": rows(con, "SELECT * FROM 加代证 ORDER BY 程号,新代"),
        "缺口账": rows(con, "SELECT * FROM 缺口账 ORDER BY 程号,缺口代"),
        "空桩": [r["名"] for r in rows(con, "SELECT 名 FROM 空桩名录 ORDER BY 名")],
        "迁成核": 迁成核(con),
        "门闸": [门闸(con, r["程号"]) for r in rows(con, "SELECT 程号 FROM 迁程条 ORDER BY 程号")],
    }
    con.close()
    return out


def 迁成核(con=None) -> dict:
    own = con is None
    if own:
        con = connect()
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 态 IN ('成','认领','切轨','追赶','预拷') ORDER BY 程号 DESC LIMIT 1")
    if not 程:
        程 = rows(con, "SELECT * FROM 迁程条 ORDER BY 程号 DESC LIMIT 1")
    if not 程:
        out = {"通过": False, "原因": "无迁程", "预拷已入": False, "追赶收敛": False, "切轨已合": False, "对端已起": False}
        if own:
            con.close()
        return out
    程号 = 程[0]["程号"]
    预拷已入 = bool(rows(con, "SELECT 1 FROM 预拷流水 WHERE 程号=?", (程号,)))
    环 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? ORDER BY 迭代 DESC LIMIT 1", (程号,))
    追赶收敛 = bool(环 and 环[0]["收敛"] == "是")
    窗 = rows(con, "SELECT * FROM 切轨窗 WHERE 程号=? ORDER BY 窗号 DESC LIMIT 1", (程号,))
    切轨已合 = bool(窗 and 窗[0]["态"] == "合")
    席 = rows(con, "SELECT * FROM 认领席 WHERE 程号=? ORDER BY 席号 DESC LIMIT 1", (程号,))
    对端已起 = bool(席 and 席[0]["态"] == "起")
    四票 = 预拷已入 and 追赶收敛 and 切轨已合 and 对端已起
    # 加代门闸：无加代证时迁程眉代徽禁亮，半跳不算世代推进完成，核代位不得单独往前跳
    闸 = 门闸(con, 程号)
    代徽亮 = 闸["亮"]
    通过 = 四票 and 代徽亮
    原因 = []
    if not 四票:
        原因.append("迁程未齐：需预拷→收敛→切轨合→对端起")
    if not 代徽亮:
        原因.append("代徽禁亮:" + ";".join(闸["原因"]))
    out = {
        "通过": 通过,
        "程号": 程号,
        "预拷已入": 预拷已入,
        "追赶收敛": 追赶收敛,
        "切轨已合": 切轨已合,
        "对端已起": 对端已起,
        "代徽亮": 代徽亮,
        "世代": 闸["世代"],
        "站": 闸["站"],
        "原因": "；".join(原因),
    }
    if own:
        con.close()
    return out


def 迁面卸净() -> dict:
    con = connect()
    for t in ("缺口账", "加代证", "页差帘", "认领席", "切轨窗", "脏页环", "预拷流水", "迁程条", "客机档"):
        con.execute(f"DELETE FROM {t}")
    con.execute("DELETE FROM 元 WHERE 键 LIKE '核代位:%' OR 键 LIKE '加代钉:%'")
    gen = int(con.execute("SELECT 值 FROM 元 WHERE 键='迁面世代'").fetchone()["值"]) + 1
    con.execute("UPDATE 元 SET 值=? WHERE 键='迁面世代'", (str(gen),))
    con.commit()
    con.close()
    return {"ok": True, "迁面世代": gen}


def 纳入客机() -> dict:
    con = connect()
    if rows(con, "SELECT 1 FROM 客机档 LIMIT 1"):
        con.close()
        return {"ok": True, "msg": "客机已在档"}
    path = 预置目录() / "预置客机.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for g in data:
        con.execute(
            "INSERT INTO 客机档(机号,名文,内存页估,态,世代) VALUES (?,?,?,?,1)",
            (g["机号"], g["名文"], int(g["内存页估"]), "闲"),
        )
    con.commit()
    con.close()
    return {"ok": True, "纳入": len(data)}


def 开迁程(机号: str = "机甲", 源宿: str = "宿甲", 对端宿: str = "宿乙") -> dict:
    con = connect()
    g = rows(con, "SELECT * FROM 客机档 WHERE 机号=?", (机号,))
    if not g:
        con.close()
        return {"ok": False, "err": "无此客机"}
    if g[0]["态"] == "迁中":
        con.close()
        return {"ok": False, "err": "客机已在迁中"}
    活 = rows(con, "SELECT * FROM 迁程条 WHERE 机号=? AND 态 NOT IN ('成','废')", (机号,))
    if 活:
        con.close()
        return {"ok": False, "err": "同机已有未完迁程"}
    程号 = _next(con, "程", "迁程条", "程号")
    页 = int(g[0]["内存页估"])
    客代 = int(g[0]["世代"])
    con.execute(
        "INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态) VALUES (?,?,?,?,?,?)",
        (程号, 机号, 源宿, 对端宿, 客代, "预拷"),
    )
    con.execute("UPDATE 客机档 SET 态='迁中' WHERE 机号=?", (机号,))
    流水号 = _next(con, "流", "预拷流水", "流水号")
    con.execute(
        "INSERT INTO 预拷流水(流水号,程号,轮次,页数,字节估,世代) VALUES (?,?,?,?,?,?)",
        (流水号, 程号, 1, 页, 页 * 4096, 客代),
    )
    # 迁成核代位与眉同代落钉，不得漂开
    con.execute(
        "INSERT INTO 元(键,值) VALUES (?,?)",
        (f"核代位:{程号}", str(客代)),
    )
    con.commit()
    con.close()
    return {"ok": True, "程号": 程号, "流水号": 流水号, "世代": 客代}


def 追赶一轮(程号: str | None = None) -> dict:
    con = connect()
    if not 程号:
        活 = rows(con, "SELECT * FROM 迁程条 WHERE 态 IN ('预拷','追赶') ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            con.close()
            return {"ok": False, "err": "无追赶中的迁程"}
        程号 = 活[0]["程号"]
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    if not 程 or 程[0]["态"] not in ("预拷", "追赶"):
        con.close()
        return {"ok": False, "err": "迁程不可追赶"}
    预 = rows(con, "SELECT * FROM 预拷流水 WHERE 程号=? ORDER BY 轮次 DESC LIMIT 1", (程号,))
    if not 预:
        con.close()
        return {"ok": False, "err": "无预拷不可追赶"}
    既有 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? ORDER BY 迭代 DESC LIMIT 1", (程号,))
    迭代 = (既有[0]["迭代"] + 1) if 既有 else 1
    # 收敛：第二轮起脏页压到阈值阈值的 5% 以下（模拟）
    基 = max(1, int(预[0]["页数"]))
    脏 = max(0, 基 // (8 * 迭代))
    收敛 = "是" if 脏 <= max(1, 基 // 64) or 迭代 >= 3 else "否"
    环号 = _next(con, "环", "脏页环", "环号")
    con.execute(
        "INSERT INTO 脏页环(环号,程号,迭代,脏页数,收敛) VALUES (?,?,?,?,?)",
        (环号, 程号, 迭代, 脏, 收敛),
    )
    con.execute("UPDATE 迁程条 SET 态='追赶' WHERE 程号=?", (程号,))
    con.commit()
    con.close()
    return {"ok": True, "环号": 环号, "迭代": 迭代, "脏页数": 脏, "收敛": 收敛}


def 开窗切轨(程号: str | None = None) -> dict:
    con = connect()
    if not 程号:
        活 = rows(con, "SELECT * FROM 迁程条 WHERE 态='追赶' ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            con.close()
            return {"ok": False, "err": "无追赶中迁程"}
        程号 = 活[0]["程号"]
    环 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? AND 收敛='是' ORDER BY 迭代 DESC LIMIT 1", (程号,))
    if not 环:
        con.close()
        return {"ok": False, "err": "脏页未收敛，拒切轨"}
    窗号 = _next(con, "窗", "切轨窗", "窗号")
    con.execute(
        "INSERT INTO 切轨窗(窗号,程号,停机毫秒,态) VALUES (?,?,?,?)",
        (窗号, 程号, 180, "合"),
    )
    con.execute("UPDATE 迁程条 SET 态='切轨' WHERE 程号=?", (程号,))
    con.execute("UPDATE 客机档 SET 态='已切' WHERE 机号=(SELECT 机号 FROM 迁程条 WHERE 程号=?)", (程号,))
    con.commit()
    con.close()
    return {"ok": True, "窗号": 窗号, "停机毫秒": 180}


def 对端认领起卷(程号: str | None = None) -> dict:
    con = connect()
    if not 程号:
        活 = rows(con, "SELECT * FROM 迁程条 WHERE 态='切轨' ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            con.close()
            return {"ok": False, "err": "无已切轨迁程"}
        程号 = 活[0]["程号"]
    窗 = rows(con, "SELECT * FROM 切轨窗 WHERE 程号=? AND 态='合'", (程号,))
    if not 窗:
        con.close()
        return {"ok": False, "err": "切轨窗未合"}
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))[0]
    预 = rows(con, "SELECT * FROM 预拷流水 WHERE 程号=? ORDER BY 轮次 DESC LIMIT 1", (程号,))[0]
    环 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? ORDER BY 迭代 DESC LIMIT 1", (程号,))[0]
    今代 = int(程["世代"])
    源页 = int(预["页数"])
    对端页 = 源页 - int(环["脏页数"])  # 追赶后对端已齐主体；差数记脏页
    席号 = _next(con, "席", "认领席", "席号")
    卷号 = f"卷-{程['对端宿']}-{程号}"
    con.execute(
        "INSERT INTO 认领席(席号,程号,对端卷号,态) VALUES (?,?,?,?)",
        (席号, 程号, 卷号, "起"),
    )
    帘号 = _next(con, "帘", "页差帘", "帘号")
    # 页差帘落当前代，字节估按当前代重估（差数*页字节），不许残留旧代估值
    con.execute(
        "INSERT INTO 页差帘(帘号,程号,源页账,对端页账,差数,世代,字节估) VALUES (?,?,?,?,?,?,?)",
        (帘号, 程号, 源页, 对端页, abs(源页 - 对端页), 今代, abs(源页 - 对端页) * 4096),
    )
    con.execute("UPDATE 迁程条 SET 态='成' WHERE 程号=?", (程号,))
    con.commit()
    核 = 迁成核(con)
    con.close()
    return {"ok": True, "席号": 席号, "对端卷号": 卷号, "帘号": 帘号, "迁成核": 核}


def 零一主链() -> dict:
    迁面卸净()
    纳入客机()
    a = 开迁程()
    if not a.get("ok"):
        return a
    b = 追赶一轮(a["程号"])
    while b.get("ok") and b.get("收敛") != "是":
        b = 追赶一轮(a["程号"])
    c = 开窗切轨(a["程号"])
    if not c.get("ok"):
        return c
    d = 对端认领起卷(a["程号"])
    return {"ok": True, "开迁": a, "追赶": b, "切轨": c, "认领": d, "迁成核": d.get("迁成核")}


# ---------------- 加代（generation pin）服务面 ----------------

def 加代门闸(程号: str | None = None) -> dict:
    con = connect()
    闸 = 门闸(con, 程号)
    con.close()
    return 闸


def 同票提交加代(程号: str, 新代: int | None = None) -> dict:
    return 同票加代(程号, 新代)


def 置加代钉(程号: str, 新代: int) -> dict:
    con = connect()
    程 = rows(con, "SELECT 世代 FROM 迁程条 WHERE 程号=?", (程号,))
    con.close()
    if not 程:
        return {"ok": False, "err": "加代-无迁程"}
    return 置钉(程号, int(程[0]["世代"]), 新代)


def 落缺口再扫(程号: str) -> dict:
    return 扫缺口(程号)


def 补缺口再扫(程号: str) -> dict:
    return 补代再扫(程号)


def 清半写残(程号: str) -> dict:
    return 清残(程号)


def 抽证(程号: str, 新代: int | None = None) -> dict:
    return 抽加代证(程号, 新代)


def 半写种子(程号: str, 目标代: int, 只改: str = "客机档") -> dict:
    return 半写加代(程号, 目标代, 只改)
