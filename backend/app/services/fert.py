"""施肥记录领域服务：复核人不能是施用人，已复核的施肥单不能直接撤回。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, reject, text_of
from app.store import store


class FertService(BaseModuleService):
    MODULE = "fert"
    ENTITY = "施肥单"
    LIST_FIELDS = ["施肥单号", "批次编号", "肥料名称", "用量克", "操作人", "施用时间", "备注"]
    DETAIL_FIELDS = ["复核人", "撤回原因"]
    REQUIRED_FIELDS = ["施肥单号", "批次编号", "肥料名称", "用量克", "操作人", "施用时间"]
    NUMERIC_FIELDS = ["用量克"]
    STATUS_ORDER = ["待施用", "已施用", "已复核", "已撤回"]
    ACTION_RULES = {"确认施用": "已施用", "提交复核": "已复核", "撤回施肥": "已撤回"}
    TRANSITIONS = {
        "确认施用": ["待施用"],
        "提交复核": ["已施用"],
        "撤回施肥": ["待施用", "已施用"],
    }
    NEGATIVE_ACTIONS = ["撤回施肥"]
    CLOSED_STATUSES = ["已复核", "已撤回"]
    LINKS = [{"label": "施肥批次", "module": "batch", "field": "批次编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "施肥单号")
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if action == "确认施用":
            if batch is None:
                reject(f"批次 {text_of(entry, '批次编号')} 不存在，施肥单 {code} 无法确认施用")
            if batch["status"] == "已出圃":
                reject(f"批次 {batch['批次编号']} 已出圃，不能再补录施肥")
            if as_float(entry.get("用量克")) <= 0:
                reject(f"施肥单 {code} 的用量克必须大于 0")
        elif action == "提交复核":
            if not operator:
                reject(f"施肥单 {code} 提交复核时必须带上复核人")
            if operator == text_of(entry, "操作人"):
                reject(f"施肥单 {code} 的复核人不能和施用人 {operator} 是同一个人")
            entry["复核人"] = operator
        elif action == "撤回施肥":
            reason = str(values.get("撤回原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"施肥单 {code} 撤回时必须写明撤回原因")
            entry["撤回原因"] = reason

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("复核人", "")
        entry.setdefault("撤回原因", "")

    def related(self, entry) -> list[dict[str, Any]]:
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is None:
            return []
        return [{
            "module": "batch",
            "label": f"育苗批次 {batch['批次编号']}",
            "id": batch["id"],
            "status": batch["status"],
            "summary": f"实际 {batch['实际数量']} 株",
        }]
