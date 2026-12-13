"""播种作业领域服务：开始播种要穴盘在架且批次仍在播种中，完成播种回写穴盘和批次的实际数量。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, as_int, reject, text_of
from app.store import store


class SowingService(BaseModuleService):
    MODULE = "sowing"
    ENTITY = "播种单"
    LIST_FIELDS = ["播种单号", "批次编号", "穴盘编号", "播种粒数", "操作人", "作业时间", "备注"]
    DETAIL_FIELDS = ["穴盘数量", "实际粒数"]
    REQUIRED_FIELDS = ["播种单号", "批次编号", "穴盘编号", "播种粒数", "操作人", "作业时间"]
    NUMERIC_FIELDS = ["播种粒数"]
    STATUS_ORDER = ["待执行", "执行中", "已完成", "已作废"]
    ACTION_RULES = {"开始播种": "执行中", "完成播种": "已完成", "作废播种": "已作废"}
    TRANSITIONS = {
        "开始播种": ["待执行"],
        "完成播种": ["执行中"],
        "作废播种": ["待执行", "执行中"],
    }
    NEGATIVE_ACTIONS = ["作废播种"]
    CLOSED_STATUSES = ["已完成", "已作废"]
    LINKS = [
        {"label": "播种穴盘", "module": "tray", "field": "穴盘编号"},
        {"label": "播种批次", "module": "batch", "field": "批次编号"},
    ]

    def capacity(self, entry: dict[str, Any]) -> int:
        tray = store.find_by("tray", "穴盘编号", text_of(entry, "穴盘编号"))
        cells = as_int(tray.get("规格孔数")) if tray else 0
        return cells * max(1, as_int(entry.get("穴盘数量"), 1))

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "播种单号")
        tray_code = text_of(entry, "穴盘编号")
        tray = store.find_by("tray", "穴盘编号", tray_code)
        if tray is None:
            reject(f"穴盘 {tray_code} 不存在，播种单 {code} 无法执行")
        if action == "开始播种":
            if tray["status"] != "已摆放":
                reject(f"穴盘 {tray_code} 当前是「{tray['status']}」，只有已摆放才能开始播种")
            if text_of(tray, "批次编号") != text_of(entry, "批次编号"):
                reject(
                    f"穴盘 {tray_code} 绑定的是批次 {text_of(tray, '批次编号')}，"
                    f"与播种单 {code} 的批次不一致"
                )
            batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
            if batch is None:
                reject(f"批次 {text_of(entry, '批次编号')} 不存在，播种单 {code} 无法执行")
            if batch["status"] != "播种中":
                reject(f"批次 {batch['批次编号']} 当前是「{batch['status']}」，只有播种中才能开始播种")
            busy = [row for row in store.where("sowing", 穴盘编号=tray_code)
                    if row["status"] == "执行中" and row["id"] != entry["id"]]
            if busy:
                reject(f"穴盘 {tray_code} 上已有执行中的播种单 {busy[0]['播种单号']}，不能同时开工")
            planned = as_int(entry.get("播种粒数"))
            if planned <= 0:
                reject(f"播种单 {code} 的播种粒数必须大于 0")
            if planned > self.capacity(entry):
                reject(
                    f"播种单 {code} 计划 {planned} 粒，超过穴盘 {tray_code} 的容量 "
                    f"{self.capacity(entry)} 粒"
                )
        elif action == "完成播种":
            actual = as_int(values.get("实际粒数") or entry.get("实际粒数") or entry.get("播种粒数"))
            if actual <= 0:
                reject(f"播种单 {code} 必须回填大于 0 的实际粒数才能完成")
            if actual > self.capacity(entry):
                reject(
                    f"播种单 {code} 实际 {actual} 粒，超过穴盘 {tray_code} 的容量 "
                    f"{self.capacity(entry)} 粒"
                )
            entry["实际粒数"] = actual
            per_tray = round(actual / max(1, as_int(entry.get("穴盘数量"), 1)))
            tray["已播粒数"] = per_tray
            batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
            if batch is not None:
                done = sum(as_int(row.get("实际粒数")) for row in store.where("sowing", 批次编号=batch["批次编号"])
                           if row["status"] == "已完成" or row["id"] == entry["id"])
                batch["实际数量"] = done
        elif action == "作废播种":
            done = [row for row in store.where("sowing", 穴盘编号=tray_code)
                    if row["status"] == "已完成" and row["id"] != entry["id"]]
            if entry["status"] == "执行中" and done:
                reject(
                    f"穴盘 {tray_code} 上已有完成的播种单 {done[0]['播种单号']}，"
                    f"播种单 {code} 不能作废"
                )
            entry["实际粒数"] = 0

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("穴盘数量", 1)
        entry.setdefault("实际粒数", 0)

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        tray = store.find_by("tray", "穴盘编号", text_of(entry, "穴盘编号"))
        if tray is not None:
            result.append({
                "module": "tray",
                "label": f"穴盘 {tray['穴盘编号']}",
                "id": tray["id"],
                "status": tray["status"],
                "summary": f"已播 {tray['已播粒数']} 粒",
            })
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is not None:
            result.append({
                "module": "batch",
                "label": f"育苗批次 {batch['批次编号']}",
                "id": batch["id"],
                "status": batch["status"],
                "summary": f"实际 {batch['实际数量']} 株",
            })
        return result
