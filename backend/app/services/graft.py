"""嫁接记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GraftService(BaseModuleService):
    MODULE = "graft"
    ENTITY = "嫁接单"
    OPERATION_TERM = "完成嫁接"
    ACTION_HOLD = None
    LIST_FIELDS = ["嫁接单号", "批次编号", "砧木品种", "接穗品种", "操作人", "成活率", "备注"]
    REQUIRED_FIELDS = ["嫁接单号", "批次编号", "砧木品种"]
    STATUS_ORDER = ["待嫁接", "已嫁接", "已统计", "已作废"]
    ACTION_RULES = {"完成嫁接": "已嫁接", "统计成活": "已统计", "作废嫁接": "已作废"}
    NEGATIVE_ACTIONS = ["作废嫁接"]
