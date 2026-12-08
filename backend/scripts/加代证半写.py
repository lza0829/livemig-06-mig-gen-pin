"""加代证半写 · 半格处杀掉进程的可复现种子与收口演练。

用法：
  python -I scripts/加代证半写.py [靶站]

靶站：客机档（默认）/ 预拷流水 / 迁程眉 / 页差帘 / 迁成核。
只动一处、不写加代证，模拟进程在同票半格被杀；随后读证、清残、再加看绿、抽证再加看红。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import service  # noqa: E402
from app.modules.迁程世代钉.gen_gap_scan import 半写加代  # noqa: E402


def 半写演练(靶: str = "客机档") -> dict:
    from app.seed import 初始化库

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

    # 先有一张合法加代证（1->2），再在 2->3 的半格被杀
    service.同票提交加代(程号, 2)
    报 = 半写加代(程号, 3, 靶)

    读证 = service.总览()["加代证"]
    红闸 = service.加代门闸(程号)
    清 = service.清半写残(程号)
    绿加 = service.同票提交加代(程号, 3)
    抽 = service.抽证(程号, 3)
    红加 = service.同票提交加代(程号, 4)
    return {
        "半写靶": 靶,
        "半写闸": 报["闸"]["态"],
        "半写原因": 报["闸"]["原因"],
        "现存证": [(z["证号"], z["旧代"], z["新代"]) for z in 读证],
        "清残闸": 清["闸"]["态"],
        "清完再加": 绿加["闸"]["态"],
        "抽证后闸": 抽["闸"]["态"],
        "抽证再加": "红" if not 红加["ok"] and 红加["err"].startswith("加代-") else "异常",
    }


if __name__ == "__main__":
    靶 = sys.argv[1] if len(sys.argv) > 1 else "客机档"
    报 = 半写演练(靶)
    for k, v in 报.items():
        print(f"{k}: {v}")
    绿 = 报["半写闸"] == "红" and 报["清残闸"] == "绿" and 报["清完再加"] == "绿" and 报["抽证后闸"] == "红"
    sys.exit(0 if 绿 else 1)
