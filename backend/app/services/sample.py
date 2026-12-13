"""抽样检测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SampleService(BaseModuleService):
    MODULE = "sample"
    ENTITY = "检测样"
    OPERATION_TERM = "送检样品"
    ACTION_HOLD = None
    LIST_FIELDS = ["样品编号", "批次编号", "检测项目", "取样部位", "送检人", "检测结果", "备注"]
    REQUIRED_FIELDS = ["样品编号", "批次编号", "检测项目"]
    STATUS_ORDER = ["待送检", "检测中", "已出结果", "已复检"]
    ACTION_RULES = {"送检样品": "检测中", "登记结果": "已出结果", "发起复检": "已复检"}
    NEGATIVE_ACTIONS = []
