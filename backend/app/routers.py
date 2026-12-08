from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app import service

api = APIRouter(prefix="/api")


class 开迁体(BaseModel):
    机号: str = "机甲"
    源宿: str = "宿甲"
    对端宿: str = "宿乙"


class 程号体(BaseModel):
    程号: str | None = None


class 加代体(BaseModel):
    程号: str
    新代: int | None = None


class 钉体(BaseModel):
    程号: str
    新代: int


class 半写体(BaseModel):
    程号: str
    目标代: int
    只改: str = "客机档"


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "活迁"}


@api.get("/总览")
def 总览():
    return service.总览()


@api.get("/迁成核")
def 迁成核():
    return service.迁成核()


@api.post("/迁面卸净")
def 迁面卸净():
    return service.迁面卸净()


@api.post("/纳入客机")
def 纳入客机():
    return service.纳入客机()


@api.post("/开迁程")
def 开迁程(body: 开迁体):
    return service.开迁程(body.机号, body.源宿, body.对端宿)


@api.post("/追赶一轮")
def 追赶一轮(body: 程号体 = 程号体()):
    return service.追赶一轮(body.程号)


@api.post("/开窗切轨")
def 开窗切轨(body: 程号体 = 程号体()):
    return service.开窗切轨(body.程号)


@api.post("/对端认领起卷")
def 对端认领起卷(body: 程号体 = 程号体()):
    return service.对端认领起卷(body.程号)


@api.post("/零一主链")
def 零一主链():
    return service.零一主链()


# ---------------- 加代（generation pin） ----------------

@api.get("/加代门闸")
def 加代门闸(程号: str | None = None):
    return service.加代门闸(程号)


@api.post("/同票加代")
def 同票加代(body: 加代体):
    return service.同票提交加代(body.程号, body.新代)


@api.post("/置加代钉")
def 置加代钉(body: 钉体):
    return service.置加代钉(body.程号, body.新代)


@api.post("/扫缺口")
def 扫缺口(body: 程号体):
    return service.落缺口再扫(body.程号)


@api.post("/补代再扫")
def 补代再扫(body: 程号体):
    return service.补缺口再扫(body.程号)


@api.post("/清残")
def 清残(body: 程号体):
    return service.清半写残(body.程号)


@api.post("/抽证")
def 抽证(body: 加代体):
    return service.抽证(body.程号, body.新代)


@api.post("/半写种子")
def 半写种子(body: 半写体):
    return service.半写种子(body.程号, body.目标代, body.只改)
