"""病害上报领域服务：确诊要看发病面积是否超过本批次已播数量，结案要求没有待巡检单据。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, reject, text_of
from app.store import store

OPEN_STATUSES = ("待诊断", "已确诊", "处置中")


class DiseaseService(BaseModuleService):
    MODULE = "disease"
    ENTITY = "病害单"
    LIST_FIELDS = ["病害单号", "批次编号", "病害名称", "发病面积", "上报人", "处置方案", "备注"]
    DETAIL_FIELDS = ["来源巡检单", "复核人"]
    REQUIRED_FIELDS = ["病害单号", "批次编号", "病害名称", "发病面积", "上报人"]
    NUMERIC_FIELDS = ["发病面积"]
    STATUS_ORDER = ["待诊断", "已确诊", "处置中", "已结案"]
    ACTION_RULES = {"提交诊断": "已确诊", "开始处置": "处置中", "结案病害": "已结案"}
    TRANSITIONS = {"提交诊断": ["待诊断"], "开始处置": ["已确诊"], "结案病害": ["处置中"]}
    NEGATIVE_ACTIONS = []
    CLOSED_STATUSES = ["已结案"]
    LINKS = [
        {"label": "发病批次", "module": "batch", "field": "批次编号"},
        {"label": "来源巡检单", "module": "patrol", "field": "来源巡检单"},
    ]

    def sown_of(self, batch_code: str) -> int:
        return sum(as_float(row.get("已播粒数")) for row in store.where("tray", 批次编号=batch_code))

    def beds_of(self, batch_code: str) -> set[str]:
        return {
            text_of(row, "所在苗床")
            for row in store.where("tray", 批次编号=batch_code)
            if text_of(row, "所在苗床")
        }

    def refresh_isolation(self, batch_code: str) -> None:
        batch = store.find_by("batch", "批次编号", batch_code)
        if batch is None:
            return
        batch["病害隔离"] = any(
            row["status"] in OPEN_STATUSES for row in store.where("disease", 批次编号=batch_code)
        )

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "病害单号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("batch", "批次编号", batch_code)
        if batch is None:
            reject(f"批次 {batch_code} 不存在，病害单 {code} 无法处理")
        if action == "提交诊断":
            area = as_float(values.get("发病面积") or entry.get("发病面积"))
            if area <= 0:
                reject(f"病害单 {code} 的发病面积必须大于 0 才能确诊")
            sown = self.sown_of(batch_code)
            if sown > 0 and area > sown:
                reject(
                    f"病害单 {code} 的发病面积 {area} 超过批次 {batch_code} 已播数量 {sown}，"
                    "请核对后再确诊"
                )
            entry["发病面积"] = area
            batch["病害隔离"] = True
        elif action == "开始处置":
            plan = str(values.get("处置方案") or entry.get("处置方案") or "").strip()
            if not plan:
                reject(f"病害单 {code} 开始处置前必须写明处置方案")
            entry["处置方案"] = plan
        elif action == "结案病害":
            if not operator:
                reject(f"病害单 {code} 结案时必须带上复核人")
            if operator == text_of(entry, "上报人"):
                reject(f"病害单 {code} 的复核人不能和上报人 {operator} 是同一个人")
            beds = self.beds_of(batch_code)
            waiting = [
                row for row in store.rows("patrol")
                if row["status"] == "待巡检" and text_of(row, "苗床编号") in beds
            ]
            if waiting:
                reject(
                    f"批次 {batch_code} 所在苗床还有 {len(waiting)} 张待巡检单"
                    f"（{'、'.join(row['巡检单号'] for row in waiting[:3])}），不能结案"
                )
            entry["复核人"] = operator
            self.refresh_isolation(batch_code)

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("来源巡检单", "")
        entry.setdefault("复核人", "")

    def related(self, entry) -> list[dict[str, Any]]:
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is None:
            return []
        return [{
            "module": "batch",
            "label": f"育苗批次 {batch['批次编号']}",
            "id": batch["id"],
            "status": batch["status"],
            "summary": f"病害隔离：{'是' if batch.get('病害隔离') else '否'}",
        }]
