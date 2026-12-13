"""包装规格领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PackService(BaseModuleService):
    MODULE = "pack"
    ENTITY = "包装规格"
    OPERATION_TERM = "启用规格"
    ACTION_HOLD = None
    LIST_FIELDS = ["规格编号", "包装形式", "每箱数量", "标签模板", "维护人", "启用状态", "备注"]
    REQUIRED_FIELDS = ["规格编号", "包装形式", "每箱数量"]
    STATUS_ORDER = ["待启用", "已启用", "已停用"]
    ACTION_RULES = {"启用规格": "已启用", "停用规格": "已停用", "修订规格": "待启用"}
    NEGATIVE_ACTIONS = ["停用规格"]
