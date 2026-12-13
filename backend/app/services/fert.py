"""施肥记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class FertService(BaseModuleService):
    MODULE = "fert"
    ENTITY = "施肥单"
    OPERATION_TERM = "确认施用"
    ACTION_HOLD = None
    LIST_FIELDS = ["施肥单号", "批次编号", "肥料名称", "用量克", "操作人", "施用时间", "备注"]
    REQUIRED_FIELDS = ["施肥单号", "批次编号", "肥料名称"]
    STATUS_ORDER = ["待施用", "已施用", "已复核", "已撤回"]
    ACTION_RULES = {"确认施用": "已施用", "提交复核": "已复核", "撤回施肥": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回施肥"]
