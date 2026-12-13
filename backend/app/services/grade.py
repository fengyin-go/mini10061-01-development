"""分级定等领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GradeService(BaseModuleService):
    MODULE = "grade"
    ENTITY = "分级单"
    OPERATION_TERM = "提交分级"
    ACTION_HOLD = None
    LIST_FIELDS = ["分级单号", "批次编号", "等级标准", "合格数量", "判定人", "判定时间", "备注"]
    REQUIRED_FIELDS = ["分级单号", "批次编号", "等级标准"]
    STATUS_ORDER = ["待分级", "已分级", "已复核", "已退回"]
    ACTION_RULES = {"提交分级": "已分级", "提交复核": "已复核", "退回分级": "已退回"}
    NEGATIVE_ACTIONS = []
