"""灌溉计划领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class IrrigationService(BaseModuleService):
    MODULE = "irrigation"
    ENTITY = "灌溉单"
    OPERATION_TERM = "开始灌溉"
    ACTION_HOLD = None
    LIST_FIELDS = ["灌溉单号", "苗床编号", "用水量升", "计划时间", "操作人", "执行状态", "备注"]
    REQUIRED_FIELDS = ["灌溉单号", "苗床编号", "用水量升"]
    STATUS_ORDER = ["待执行", "执行中", "已完成", "已跳过"]
    ACTION_RULES = {"开始灌溉": "执行中", "完成灌溉": "已完成", "跳过灌溉": "已跳过"}
    NEGATIVE_ACTIONS = []
