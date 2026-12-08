"""加代证必须归零：迁面卸净后证、缺口、核代位、钉全部归零，世代从旧代 1 重新起步；
gen_pin_ok 种子写旧代数值和待加的新代，钉在同票提交时被核对并拔走。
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


def test_卸净后加代证与代位归零(c):
    程号 = c.post("/api/零一主链").json()["迁成核"]["程号"]
    c.post("/api/同票加代", json={"程号": 程号, "新代": 2})
    c.post("/api/半写种子", json={"程号": 程号, "目标代": 3, "只改": "迁程眉"})
    c.post("/api/扫缺口", json={"程号": 程号})
    ov = c.get("/api/总览").json()
    assert ov["加代证"] and ov["缺口账"]

    r = c.post("/api/迁面卸净").json()
    assert r["ok"] is True
    ov = c.get("/api/总览").json()
    assert ov["加代证"] == []
    assert ov["缺口账"] == []
    assert ov["迁程"] == [] and ov["页差"] == []

    # 重新纳入开程，世代回到旧代 1，五站同代即绿
    c.post("/api/纳入客机")
    开 = c.post("/api/开迁程", json={"机号": "机甲", "源宿": "宿甲", "对端宿": "宿乙"}).json()
    assert 开["ok"] and 开["世代"] == 1
    ov = c.get("/api/总览").json()
    新机 = next(x for x in ov["客机"] if x["机号"] == "机甲")
    新水 = ov["预拷"][0]
    assert 新机["世代"] == 1 and 新水["世代"] == 1


def test_gen_pin_ok_写旧代与待加新代_同票拔钉(c):
    程号 = c.post("/api/零一主链").json()["迁成核"]["程号"]
    # 种子：写旧代数值（当前 1）和待加的新代（2）
    p = c.post("/api/置加代钉", json={"程号": 程号, "新代": 2}).json()
    assert p["ok"] and p["旧代"] == 1 and p["新代"] == 2

    # 钉上的旧代必须等于现世代，跳代提交即钉失
    bad = c.post("/api/同票加代", json={"程号": 程号, "新代": 3}).json()
    assert bad["ok"] is False and bad["err"].startswith("加代-钉失")

    ok = c.post("/api/同票加代", json={"程号": 程号, "新代": 2}).json()
    assert ok["ok"] and ok["证号"].startswith("证")
    # 同票提交后钉被拔走
    from app.modules.迁程世代钉.gen_same_tx import 读钉

    assert 读钉(程号) is None
    闸 = c.get(f"/api/加代门闸?程号={程号}").json()
    assert 闸["亮"] and 闸["世代"] == 2
