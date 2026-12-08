"""加代同代可见：五站（迁程眉/客机档/预拷流水/页差帘/迁成核）必须同代，
旧代与新代在同一屏（总览/门闸）可翻；页差帘字节估跟着新代走；邻程加代带不走本程。
"""
from __future__ import annotations

import os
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


def _成程(c, 机号="机甲"):
    r = c.post("/api/零一主链").json()
    return r["迁成核"]["程号"]


def test_加代后五站同代且新旧代同屏(c):
    程号 = _成程(c)
    r = c.post("/api/同票加代", json={"程号": 程号, "新代": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    # 导出四件：程号、旧代、新代、证号
    assert body["旧代"] == 1 and body["新代"] == 2
    assert body["证号"].startswith("证")
    assert body["程号"] == 程号

    ov = c.get("/api/总览").json()
    闸 = next(g for g in ov["门闸"] if g["程号"] == 程号)
    # 五站同代可见
    assert 闸["态"] == "绿" and 闸["亮"] is True
    assert set(闸["站"].values()) == {2}
    assert set(闸["站"]) == {"迁程眉", "客机档", "预拷流水", "页差帘", "迁成核"}
    # 旧代与新代同一屏能翻：证链记旧1新2，门闸显示新代
    证 = ov["加代证"][0]
    assert (证["程号"], 证["旧代"], 证["新代"]) == (程号, 1, 2)
    assert 闸["世代"] == 2


def test_页差帘字节估跟新代(c):
    程号 = _成程(c)
    ov0 = c.get("/api/总览").json()
    帘0 = next(x for x in ov0["页差"] if x["程号"] == 程号)
    assert 帘0["字节估"] == 帘0["差数"] * 4096

    r = c.post("/api/同票加代", json={"程号": 程号, "新代": 2}).json()
    assert r["ok"] is True
    ov = c.get("/api/总览").json()
    帘 = next(x for x in ov["页差"] if x["程号"] == 程号)
    assert 帘["世代"] == 2
    assert 帘["字节估"] == 帘["差数"] * 4096
    # 迁成核在同代下通过
    核 = c.get("/api/迁成核").json()
    assert 核["通过"] is True and 核["代徽亮"] is True


def test_邻程加代带不走本程代位(c):
    程甲 = _成程(c)
    c.post("/api/开迁程", json={"机号": "机乙", "源宿": "宿甲", "对端宿": "宿丙"})
    ov = c.get("/api/总览").json()
    程乙 = next(x["程号"] for x in ov["迁程"] if x["机号"] == "机乙")

    r = c.post("/api/同票加代", json={"程号": 程甲, "新代": 2}).json()
    assert r["ok"] is True

    ov = c.get("/api/总览").json()
    乙程 = next(x for x in ov["迁程"] if x["程号"] == 程乙)
    乙机 = next(x for x in ov["客机"] if x["机号"] == "机乙")
    乙水 = next(x for x in ov["预拷"] if x["程号"] == 程乙)
    闸乙 = next(g for g in ov["门闸"] if g["程号"] == 程乙)
    assert 乙程["世代"] == 1 and 乙机["世代"] == 1 and 乙水["世代"] == 1
    assert 闸乙["站"]["迁成核"] == 1
    # 甲仍绿，乙的页差帘缺席不连累甲
    闸甲 = next(g for g in ov["门闸"] if g["程号"] == 程甲)
    assert 闸甲["亮"] is True


def test_钉失配拒加(c):
    程号 = _成程(c)
    c.post("/api/置加代钉", json={"程号": 程号, "新代": 9})
    r = c.post("/api/同票加代", json={"程号": 程号, "新代": 2}).json()
    assert r["ok"] is False
    assert r["err"].startswith("加代-钉失")
