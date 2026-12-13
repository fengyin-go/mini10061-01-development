"""追溯码领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TraceService(BaseModuleService):
    MODULE = "trace"
    ENTITY = "追溯码"
    OPERATION_TERM = "生成追溯码"
    ACTION_HOLD = None
    LIST_FIELDS = ["追溯码", "批次编号", "出圃单号", "生成时间", "生成人", "扫码次数", "备注"]
    REQUIRED_FIELDS = ["追溯码", "批次编号", "出圃单号"]
    STATUS_ORDER = ["待生成", "已生成", "已作废"]
    ACTION_RULES = {"生成追溯码": "已生成", "作废追溯码": "已作废", "重新生成": "已生成"}
    NEGATIVE_ACTIONS = ["作废追溯码"]
