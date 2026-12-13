"""环境告警领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class AlarmService(BaseModuleService):
    MODULE = "alarm"
    ENTITY = "告警单"
    OPERATION_TERM = "接手处理"
    ACTION_HOLD = None
    LIST_FIELDS = ["告警编号", "读数编号", "告警类型", "触发阈值", "处理人", "处理时限", "备注"]
    REQUIRED_FIELDS = ["告警编号", "读数编号", "告警类型"]
    STATUS_ORDER = ["待处理", "处理中", "已解除", "已升级"]
    ACTION_RULES = {"接手处理": "处理中", "解除告警": "已解除", "升级告警": "已升级"}
    NEGATIVE_ACTIONS = []
