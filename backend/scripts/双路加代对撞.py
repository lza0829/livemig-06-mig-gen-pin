"""双路加代对撞 · 真双线程同时同票加代。

用法：
  python -I scripts/双路加代对撞.py                # 自建一条成程后对撞
  python -I scripts/双路加代对撞.py 程001 3        # 指定程号与新代

只收一笔成功，另一笔必须失败闭（错码 加代-对撞），证表每个新代只许一行。
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import connect  # noqa: E402
from app.modules.迁程世代钉.gen_same_tx import 同票加代  # noqa: E402


def 双路对撞(程号: str, 新代: int) -> dict:
    果: list[dict] = []

    def _一路():
        try:
            果.append(同票加代(程号, 新代))
        except Exception as e:  # noqa: BLE001
            果.append({"ok": False, "err": f"异常:{e!r}"})

    t1 = threading.Thread(target=_一路)
    t2 = threading.Thread(target=_一路)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    con = connect()
    证行 = con.execute(
        "SELECT COUNT(*) AS c FROM 加代证 WHERE 程号=? AND 新代=?",
        (程号, 新代),
    ).fetchone()["c"]
    闸行 = con.execute("SELECT 世代 FROM 迁程条 WHERE 程号=?", (程号,)).fetchone()
    con.close()
    赢 = [x for x in 果 if x.get("ok")]
    输 = [x for x in 果 if not x.get("ok")]
    return {
        "ok": len(赢) == 1 and len(输) == 1 and 证行 == 1,
        "成功": 赢,
        "失败": 输,
        "证行数": 证行,
        "眉代": 闸行["世代"] if 闸行 else None,
    }


def _自建成程() -> str:
    from app.seed import 初始化库
    from app import service

    初始化库()
    service.迁面卸净()
    service.纳入客机()
    a = service.开迁程()
    程号 = a["程号"]
    b = service.追赶一轮(程号)
    while b.get("收敛") != "是":
        b = service.追赶一轮(程号)
    service.开窗切轨(程号)
    service.对端认领起卷(程号)
    return 程号


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        程号, 新代 = sys.argv[1], int(sys.argv[2])
    else:
        程号, 新代 = _自建成程(), 2
    报 = 双路对撞(程号, 新代)
    print("双路加代对撞：")
    for x in 报["成功"]:
        print("  成功笔:", x.get("证号"), x.get("旧代"), "->", x.get("新代"))
    for x in 报["失败"]:
        print("  失败闭:", x.get("err"))
    print("  证表行数:", 报["证行数"], " 眉代:", 报["眉代"], " 判定:", "绿" if 报["ok"] else "红")
    sys.exit(0 if 报["ok"] else 1)
