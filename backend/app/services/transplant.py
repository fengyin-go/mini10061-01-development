"""移栽任务领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TransplantService(BaseModuleService):
    MODULE = "transplant"
    ENTITY = "移栽单"
    OPERATION_TERM = "开始移栽"
    ACTION_HOLD = None
    LIST_FIELDS = ["移栽单号", "批次编号", "目标苗床", "移栽数量", "操作人", "计划日期", "备注"]
    REQUIRED_FIELDS = ["移栽单号", "批次编号", "目标苗床"]
    STATUS_ORDER = ["待移栽", "移栽中", "已完成", "已取消"]
    ACTION_RULES = {"开始移栽": "移栽中", "完成移栽": "已完成", "取消移栽": "已取消"}
    NEGATIVE_ACTIONS = []
