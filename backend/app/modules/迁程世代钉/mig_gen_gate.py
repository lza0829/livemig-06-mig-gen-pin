"""空桩 · 迁程世代钉 · mig_gen_gate

加代门闸：五站（迁程眉/客机档/预拷流水/页差帘/迁成核代位）必须同代可见，
世代越过 1 必须有同程加代证链兜底，页差帘字节估必须按当前代重估。
任一站半跳、证缺席、页差按旧代估字节，代徽即红、禁亮，迁成核不得放行。
"""
from __future__ import annotations

from app.db import rows

页字节 = 4096

# 错码统一前缀「加代」，世代半跳类错误全部归此前缀
加代_无迁程 = "加代-无迁程"
加代_门闸红 = "加代-门闸红"
加代_新代不进 = "加代-新代不进"
加代_证已存 = "加代-证已存"
加代_对撞 = "加代-对撞"
加代_钉失 = "加代-钉失"
加代_无证 = "加代-无证"
加代_无残可清 = "加代-无残可清"
加代_缺口无 = "加代-缺口无"


def _元(con, 键: str) -> str | None:
    r = con.execute("SELECT 值 FROM 元 WHERE 键=?", (键,)).fetchone()
    return r["值"] if r else None


def 证链(con, 程号: str) -> list[dict]:
    return rows(
        con,
        "SELECT 证号,程号,旧代,新代 FROM 加代证 WHERE 程号=? ORDER BY 新代",
        (程号,),
    )


def 门闸(con, 程号: str | None = None) -> dict:
    """读门闸态。态：绿（可亮）/红（禁亮）/无（程号不存在）。"""
    if 程号 is None:
        活 = rows(con, "SELECT 程号 FROM 迁程条 ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            return {"态": "无", "亮": False, "原因": ["无迁程"], "站": {}, "证": []}
        程号 = 活[0]["程号"]

    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    if not 程:
        return {"程号": 程号, "态": "无", "亮": False, "原因": [加代_无迁程], "站": {}, "证": []}
    程 = 程[0]
    今代 = int(程["世代"])

    机 = rows(con, "SELECT 世代 FROM 客机档 WHERE 机号=?", (程["机号"],))
    客代 = int(机[0]["世代"]) if 机 else None

    水 = rows(con, "SELECT MAX(世代) AS g FROM 预拷流水 WHERE 程号=?", (程号,))
    水代 = int(水[0]["g"]) if 水 and 水[0]["g"] is not None else None

    帘 = rows(con, "SELECT * FROM 页差帘 WHERE 程号=? ORDER BY 帘号 DESC LIMIT 1", (程号,))
    帘 = 帘[0] if 帘 else None
    帘代 = int(帘["世代"]) if 帘 else None

    位原 = _元(con, f"核代位:{程号}")
    位代 = int(位原) if 位原 is not None else 今代

    站 = {
        "迁程眉": 今代,
        "客机档": 客代,
        "预拷流水": 水代,
        "页差帘": 帘代,
        "迁成核": 位代,
    }
    证 = 证链(con, 程号)
    证顶代 = max([int(z["新代"]) for z in 证], default=1)

    # 未成迁程还没有页差帘（认领起卷才落帘），只要求在场的站同代；
    # 已成迁程五站必须全在场且同代可见
    已成 = 程["态"] == "成"
    原因: list[str] = []
    for 名, 代 in 站.items():
        if 名 == "页差帘" and not 已成:
            continue
        if 代 is None:
            原因.append(f"{名}缺席")
        elif 代 != 今代:
            原因.append(f"{名}世代半跳:{代}≠{今代}")
    # 代位跳了却没有证，整笔错
    if 今代 > 1 and 证顶代 < 今代:
        原因.append(f"{加代_无证}:世代{今代}无证顶到")
    # 页差帘估字节必须跟着新代（旧代估残留即错）
    if 帘 is not None:
        应估 = int(帘["差数"]) * 页字节
        if int(帘["世代"]) != 今代 or int(帘["字节估"]) != 应估:
            原因.append(f"页差旧估:帘代{帘['世代']}估{帘['字节估']}≠应{应估}")

    态 = "绿" if not 原因 else "红"
    return {
        "程号": 程号,
        "态": 态,
        "亮": 态 == "绿",
        "世代": 今代,
        "证顶代": 证顶代,
        "站": 站,
        "证": 证,
        "原因": 原因,
    }
