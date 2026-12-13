"""苗床分区领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BedService(BaseModuleService):
    MODULE = "bed"
    ENTITY = "苗床"
    OPERATION_TERM = "启用苗床"
    ACTION_HOLD = None
    LIST_FIELDS = ["苗床编号", "温室名称", "面积平米", "朝向", "负责人", "启用状态", "备注"]
    REQUIRED_FIELDS = ["苗床编号", "温室名称", "面积平米"]
    STATUS_ORDER = ["待启用", "使用中", "休耕中", "已停用"]
    ACTION_RULES = {"启用苗床": "使用中", "转入休耕": "休耕中", "停用苗床": "已停用"}
    NEGATIVE_ACTIONS = ["停用苗床"]
