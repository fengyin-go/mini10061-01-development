"""病害上报领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DiseaseService(BaseModuleService):
    MODULE = "disease"
    ENTITY = "病害单"
    OPERATION_TERM = "提交诊断"
    ACTION_HOLD = None
    LIST_FIELDS = ["病害单号", "批次编号", "病害名称", "发病面积", "上报人", "处置方案", "备注"]
    REQUIRED_FIELDS = ["病害单号", "批次编号", "病害名称"]
    STATUS_ORDER = ["待诊断", "已确诊", "处置中", "已结案"]
    ACTION_RULES = {"提交诊断": "已确诊", "开始处置": "处置中", "结案病害": "已结案"}
    NEGATIVE_ACTIONS = []
