"""炼苗安排领域服务：结束炼苗才会把批次标记为可出圃，中止会撤销这个标记。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, reject, text_of
from app.store import store

OPEN_DISEASE = ("待诊断", "已确诊", "处置中")
VENTILATION = ("弱", "中", "强")


class HardenService(BaseModuleService):
    MODULE = "harden"
    ENTITY = "炼苗单"
    LIST_FIELDS = ["炼苗单号", "批次编号", "炼苗天数", "通风强度", "操作人", "开始日期", "备注"]
    DETAIL_FIELDS = ["中止原因"]
    REQUIRED_FIELDS = ["炼苗单号", "批次编号", "炼苗天数", "通风强度", "操作人", "开始日期"]
    NUMERIC_FIELDS = ["炼苗天数"]
    STATUS_ORDER = ["待开始", "炼苗中", "已结束", "已中止"]
    ACTION_RULES = {"开始炼苗": "炼苗中", "结束炼苗": "已结束", "中止炼苗": "已中止"}
    TRANSITIONS = {
        "开始炼苗": ["待开始"],
        "结束炼苗": ["炼苗中"],
        "中止炼苗": ["待开始", "炼苗中"],
    }
    NEGATIVE_ACTIONS = ["中止炼苗"]
    CLOSED_STATUSES = ["已结束", "已中止"]
    LINKS = [{"label": "炼苗批次", "module": "batch", "field": "批次编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "炼苗单号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("batch", "批次编号", batch_code)
        if batch is None:
            reject(f"批次 {batch_code} 不存在，炼苗单 {code} 无法执行")
        if action == "开始炼苗":
            if batch["status"] != "可移栽":
                reject(f"批次 {batch_code} 当前是「{batch['status']}」，只有可移栽才能开始炼苗")
            open_cases = [row for row in store.where("disease", 批次编号=batch_code)
                          if row["status"] in OPEN_DISEASE]
            if open_cases:
                reject(f"批次 {batch_code} 还有 {len(open_cases)} 张未结案病害单，不能开始炼苗")
            if as_float(entry.get("炼苗天数")) <= 0:
                reject(f"炼苗单 {code} 的炼苗天数必须大于 0")
            running = [row for row in store.where("harden", 批次编号=batch_code)
                       if row["status"] == "炼苗中" and row["id"] != entry["id"]]
            if running:
                reject(f"批次 {batch_code} 已有炼苗中的炼苗单 {running[0]['炼苗单号']}")
        elif action == "结束炼苗":
            level = str(values.get("通风强度") or entry.get("通风强度") or "").strip()
            if level not in VENTILATION:
                reject(f"炼苗单 {code} 的通风强度必须是{'、'.join(VENTILATION)}之一")
            entry["通风强度"] = level
            batch["已炼苗"] = True
        elif action == "中止炼苗":
            reason = str(values.get("中止原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"炼苗单 {code} 中止时必须写明原因")
            entry["中止原因"] = reason
            batch["已炼苗"] = False

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("中止原因", "")

    def related(self, entry) -> list[dict[str, Any]]:
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is None:
            return []
        return [{
            "module": "batch",
            "label": f"育苗批次 {batch['批次编号']}",
            "id": batch["id"],
            "status": batch["status"],
            "summary": f"已炼苗：{'是' if batch.get('已炼苗') else '否'}",
        }]
