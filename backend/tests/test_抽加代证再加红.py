"""抽加代证再加红：证被抽走后门闸必须红、同票加代被拒；
缺口账路径：扫缺口落单 → 补代再扫，五站与证重新同代后转绿。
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


def _到代(c, 程号, 代):
    if 代 <= 1:
        return
    r = c.post("/api/同票加代", json={"程号": 程号, "新代": 代})
    assert r.json()["ok"], r.text


def test_抽证再加红_清残后可恢复(c):
    程号 = c.post("/api/零一主链").json()["迁成核"]["程号"]
    _到代(c, 程号, 2)
    x = c.post("/api/抽证", json={"程号": 程号, "新代": 2}).json()
    assert x["ok"]
    闸 = c.get(f"/api/加代门闸?程号={程号}").json()
    assert 闸["态"] == "红"
    assert any("加代-无证" in 因 for 因 in 闸["原因"])
    # 抽证再加为红
    再 = c.post("/api/同票加代", json={"程号": 程号, "新代": 3}).json()
    assert 再["ok"] is False and 再["err"].startswith("加代-门闸红")
    # 清残回证顶代（此时无证，证顶=1）再同票可绿
    q = c.post("/api/清残", json={"程号": 程号}).json()
    assert q["退回代"] == 1 and q["闸"]["态"] == "绿"
    g = c.post("/api/同票加代", json={"程号": 程号, "新代": 2}).json()
    assert g["ok"] and g["闸"]["亮"]


def test_缺口账补代再扫收口眉跳半写(c):
    程号 = c.post("/api/零一主链").json()["迁成核"]["程号"]
    _到代(c, 程号, 2)
    # 迁程眉单独跳到 4：证顶 2，缺口 3、4
    t = c.post("/api/半写种子", json={"程号": 程号, "目标代": 4, "只改": "迁程眉"}).json()
    assert t["闸"]["态"] == "红"

    g = c.post("/api/扫缺口", json={"程号": 程号}).json()
    assert g["ok"] and g["缺口"] == [3, 4]
    assert len(g["单"]) == 2 and all(d["态"] == "待补" for d in g["单"])

    p1 = c.post("/api/补代再扫", json={"程号": 程号}).json()
    assert p1["补到代"] == 3 and p1["余缺口"] == [4]
    p2 = c.post("/api/补代再扫", json={"程号": 程号}).json()
    assert p2["补到代"] == 4 and p2["余缺口"] == []
    assert p2["闸"]["态"] == "绿" and set(p2["闸"]["站"].values()) == {4}

    ov = c.get("/api/总览").json()
    证 = [z for z in ov["加代证"] if z["程号"] == 程号]
    assert [z["新代"] for z in 证] == [2, 3, 4]
    帘 = next(x for x in ov["页差"] if x["程号"] == 程号)
    assert 帘["世代"] == 4 and 帘["字节估"] == 帘["差数"] * 4096
    assert c.get("/api/迁成核").json()["通过"] is True


def test_绿态无缺口可扫(c):
    程号 = c.post("/api/零一主链").json()["迁成核"]["程号"]
    g = c.post("/api/扫缺口", json={"程号": 程号}).json()
    assert g["ok"] and g["缺口"] == []
    p = c.post("/api/补代再扫", json={"程号": 程号}).json()
    assert p["ok"] is False and p["err"] == "加代-缺口无"
