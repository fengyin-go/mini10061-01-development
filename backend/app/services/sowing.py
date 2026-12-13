"""播种作业领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SowingService(BaseModuleService):
    MODULE = "sowing"
    ENTITY = "播种单"
    OPERATION_TERM = "开始播种"
    ACTION_HOLD = None
    LIST_FIELDS = ["播种单号", "批次编号", "穴盘编号", "播种粒数", "操作人", "作业时间", "备注"]
    REQUIRED_FIELDS = ["播种单号", "批次编号", "穴盘编号"]
    STATUS_ORDER = ["待执行", "执行中", "已完成", "已作废"]
    ACTION_RULES = {"开始播种": "执行中", "完成播种": "已完成", "作废播种": "已作废"}
    NEGATIVE_ACTIONS = ["作废播种"]
