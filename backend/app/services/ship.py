"""出圃交接领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ShipService(BaseModuleService):
    MODULE = "ship"
    ENTITY = "出圃单"
    OPERATION_TERM = "发起交接"
    ACTION_HOLD = None
    LIST_FIELDS = ["出圃单号", "批次编号", "规格编号", "出圃数量", "接收人", "交接时间", "备注"]
    REQUIRED_FIELDS = ["出圃单号", "批次编号", "规格编号"]
    STATUS_ORDER = ["待交接", "已交接", "已签收", "已拒收"]
    ACTION_RULES = {"发起交接": "已交接", "确认签收": "已签收", "登记拒收": "已拒收"}
    NEGATIVE_ACTIONS = []
