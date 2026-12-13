"""分级定等领域服务：合格数量不能超过批次尚未出圃的实际数量，复核人不能是判定人。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, reject, text_of
from app.store import store


class GradeService(BaseModuleService):
    MODULE = "grade"
    ENTITY = "分级单"
    LIST_FIELDS = ["分级单号", "批次编号", "等级标准", "合格数量", "判定人", "判定时间", "备注"]
    DETAIL_FIELDS = ["复核人", "退回原因"]
    REQUIRED_FIELDS = ["分级单号", "批次编号", "等级标准", "合格数量", "判定人", "判定时间"]
    NUMERIC_FIELDS = ["合格数量"]
    STATUS_ORDER = ["待分级", "已分级", "已复核", "已退回"]
    ACTION_RULES = {"提交分级": "已分级", "提交复核": "已复核", "退回分级": "已退回"}
    TRANSITIONS = {
        "提交分级": ["待分级", "已退回"],
        "提交复核": ["已分级"],
        "退回分级": ["已分级"],
    }
    NEGATIVE_ACTIONS = ["退回分级"]
    CLOSED_STATUSES = ["已复核"]
    LINKS = [{"label": "分级批次", "module": "batch", "field": "批次编号"}]

    def gradeable(self, batch: dict[str, Any]) -> int:
        return max(0, as_int(batch.get("实际数量")) - as_int(batch.get("已出圃数量")))

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "分级单号")
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is None:
            reject(f"批次 {text_of(entry, '批次编号')} 不存在，分级单 {code} 无法处理")
        if action == "提交分级":
            qualified = as_int(values.get("合格数量") or entry.get("合格数量"))
            if qualified <= 0:
                reject(f"分级单 {code} 的合格数量必须大于 0")
            limit = self.gradeable(batch)
            if qualified > limit:
                reject(
                    f"分级单 {code} 判定合格 {qualified} 株，超过批次 {batch['批次编号']} "
                    f"尚未出圃的 {limit} 株"
                )
            entry["合格数量"] = qualified
        elif action == "提交复核":
            if not operator:
                reject(f"分级单 {code} 提交复核时必须带上复核人")
            if operator == text_of(entry, "判定人"):
                reject(f"分级单 {code} 的复核人不能和判定人 {operator} 是同一个人")
            entry["复核人"] = operator
        elif action == "退回分级":
            reason = str(values.get("退回原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"分级单 {code} 退回时必须写明退回原因")
            entry["退回原因"] = reason

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("复核人", "")
        entry.setdefault("退回原因", "")

    def related(self, entry) -> list[dict[str, Any]]:
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is None:
            return []
        return [{
            "module": "batch",
            "label": f"育苗批次 {batch['批次编号']}",
            "id": batch["id"],
            "status": batch["status"],
            "summary": f"可分级 {self.gradeable(batch)} 株",
        }]
