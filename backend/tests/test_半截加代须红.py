"""半截加代须红：只改一处（背心号码加了、接力棒棒次没动）就是世代半跳，
代徽禁亮、迁成核不通过；清残回旧代后再加为绿；半写流水不许停在新代。
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    from app.main import app
    from app.seed import 初始化库

    初始化库()
    return TestClient(app)


def _绿程(c):
    return c.post("/api/零一主链").json()["迁成核"]["程号"]


@pytest.mark.parametrize("靶", ["客机档", "预拷流水", "迁程眉", "页差帘", "迁成核"])
def test_任一单站半跳门闸红(c, 靶):
    程号 = _绿程(c)
    # 先同票到 2 造一个有证的绿态，再半写往 3 跳
    assert c.post("/api/同票加代", json={"程号": 程号, "新代": 2}).json()["ok"]
    r = c.post("/api/半写种子", json={"程号": 程号, "目标代": 3, "只改": 靶}).json()
    assert r["ok"] is True
    闸 = c.get(f"/api/加代门闸?程号={程号}").json()
    assert 闸["态"] == "红" and 闸["亮"] is False
    assert 闸["原因"]
    # 代徽禁亮 → 迁成核不通过，代位不能单独往前跳
    核 = c.get("/api/迁成核").json()
    assert 核["通过"] is False and 核["代徽亮"] is False
    # 红态不许同票再叠
    拒 = c.post("/api/同票加代", json={"程号": 程号, "新代": 3}).json()
    assert 拒["ok"] is False and 拒["err"].startswith("加代-门闸红")


def test_半写流水不停新代_清残回旧再加绿(c):
    程号 = _绿程(c)
    c.post("/api/同票加代", json={"程号": 程号, "新代": 2})
    c.post("/api/半写种子", json={"程号": 程号, "目标代": 3, "只改": "预拷流水"})
    ov = c.get("/api/总览").json()
    水代 = {x["程号"]: x["世代"] for x in ov["预拷"]}[程号]
    assert 水代 == 3  # 半写确实落在流水上

    q = c.post("/api/清残", json={"程号": 程号}).json()
    assert q["ok"] is True and q["退回代"] == 2
    assert q["闸"]["态"] == "绿"
    ov = c.get("/api/总览").json()
    # 流水上的半写不能停在新代
    assert {x["程号"]: x["世代"] for x in ov["预拷"]}[程号] == 2
    # 清完再加为绿
    g = c.post("/api/同票加代", json={"程号": 程号, "新代": 3}).json()
    assert g["ok"] is True and g["闸"]["亮"] is True


def test_清残与半写交错后仍收口到证顶旧代(c):
    程号 = _绿程(c)
    c.post("/api/同票加代", json={"程号": 程号, "新代": 2})
    # 半写 → 清残 → 再半写，最终清残必须稳定回到证顶代 2
    for _ in range(2):
        c.post("/api/半写种子", json={"程号": 程号, "目标代": 3, "只改": "客机档"})
        q = c.post("/api/清残", json={"程号": 程号}).json()
        assert q["闸"]["态"] == "绿" and q["退回代"] == 2
    ov = c.get("/api/总览").json()
    证 = [z for z in ov["加代证"] if z["程号"] == 程号]
    assert [z["新代"] for z in 证] == [2]  # 清残不删证、不伪造证


def test_脚本_双路加代对撞只收一笔(c):
    from scripts.双路加代对撞 import 双路对撞

    程号 = _绿程(c)
    报 = 双路对撞(程号, 2)
    assert 报["ok"] is True
    assert len(报["成功"]) == 1 and len(报["失败"]) == 1
    assert 报["失败"][0]["err"] == "加代-对撞"
    assert 报["证行数"] == 1 and 报["眉代"] == 2


def test_脚本_加代证半写全链路红绿(c):
    from scripts.加代证半写 import 半写演练

    报 = 半写演练("客机档")
    assert 报["半写闸"] == "红" and 报["半写原因"]
    assert 报["清残闸"] == "绿"
    assert 报["清完再加"] == "绿"
    assert 报["抽证后闸"] == "红"
    assert 报["抽证再加"] == "红"
