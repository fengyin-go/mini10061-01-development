"""育苗批次领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BatchService(BaseModuleService):
    MODULE = "batch"
    ENTITY = "育苗批次"
    OPERATION_TERM = "登记播种"
    ACTION_HOLD = None
    LIST_FIELDS = ["批次编号", "作物名称", "播种日期", "计划出圃日", "负责人", "目标数量", "备注"]
    REQUIRED_FIELDS = ["批次编号", "作物名称", "播种日期"]
    STATUS_ORDER = ["播种中", "出苗期", "可移栽", "已出圃"]
    ACTION_RULES = {"登记播种": "出苗期", "标记可移栽": "可移栽", "办理出圃": "已出圃"}
    NEGATIVE_ACTIONS = []
