"""炼苗安排领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class HardenService(BaseModuleService):
    MODULE = "harden"
    ENTITY = "炼苗单"
    OPERATION_TERM = "开始炼苗"
    ACTION_HOLD = None
    LIST_FIELDS = ["炼苗单号", "批次编号", "炼苗天数", "通风强度", "操作人", "开始日期", "备注"]
    REQUIRED_FIELDS = ["炼苗单号", "批次编号", "炼苗天数"]
    STATUS_ORDER = ["待开始", "炼苗中", "已结束", "已中止"]
    ACTION_RULES = {"开始炼苗": "炼苗中", "结束炼苗": "已结束", "中止炼苗": "已中止"}
    NEGATIVE_ACTIONS = []
