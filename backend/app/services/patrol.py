"""巡检记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PatrolService(BaseModuleService):
    MODULE = "patrol"
    ENTITY = "巡检单"
    OPERATION_TERM = "提交巡检"
    ACTION_HOLD = None
    LIST_FIELDS = ["巡检单号", "苗床编号", "巡检人", "巡检时间", "发现问题", "处理建议", "备注"]
    REQUIRED_FIELDS = ["巡检单号", "苗床编号", "巡检人"]
    STATUS_ORDER = ["待巡检", "已巡检", "已复核", "已撤回"]
    ACTION_RULES = {"提交巡检": "已巡检", "提交复核": "已复核", "撤回巡检": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回巡检"]
