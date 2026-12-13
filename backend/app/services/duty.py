"""值班交接领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DutyService(BaseModuleService):
    MODULE = "duty"
    ENTITY = "值班单"
    OPERATION_TERM = "发起交接"
    ACTION_HOLD = None
    LIST_FIELDS = ["值班单号", "班次名称", "值守人", "接班人", "交接时间", "遗留事项", "备注"]
    REQUIRED_FIELDS = ["值班单号", "班次名称", "值守人"]
    STATUS_ORDER = ["待交接", "已交接", "已确认", "已撤回"]
    ACTION_RULES = {"发起交接": "已交接", "确认接班": "已确认", "撤回交接": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回交接"]
