"""穴盘登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TrayService(BaseModuleService):
    MODULE = "tray"
    ENTITY = "穴盘"
    OPERATION_TERM = "摆放穴盘"
    ACTION_HOLD = None
    LIST_FIELDS = ["穴盘编号", "规格孔数", "所在苗床", "批次编号", "负责人", "基质型号", "备注"]
    REQUIRED_FIELDS = ["穴盘编号", "规格孔数", "所在苗床"]
    STATUS_ORDER = ["待摆放", "已摆放", "已清空", "已报废"]
    ACTION_RULES = {"摆放穴盘": "已摆放", "清空穴盘": "已清空", "报废穴盘": "已报废"}
    NEGATIVE_ACTIONS = []
