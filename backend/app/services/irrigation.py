"""灌溉计划领域服务：同一苗床同一时刻只允许一张执行中的灌溉单，实际用水量受计划上限约束。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, as_int, reject, text_of
from app.store import store

# 实际用水量最多比计划多 50%，超出必须改计划而不是直接完成。
OVERRUN_RATIO = 1.5


class IrrigationService(BaseModuleService):
    MODULE = "irrigation"
    ENTITY = "灌溉单"
    LIST_FIELDS = ["灌溉单号", "苗床编号", "用水量升", "计划时间", "操作人", "执行状态", "备注"]
    DETAIL_FIELDS = ["实际用水量", "跳过原因"]
    REQUIRED_FIELDS = ["灌溉单号", "苗床编号", "用水量升", "计划时间", "操作人"]
    NUMERIC_FIELDS = ["用水量升"]
    STATUS_ORDER = ["待执行", "执行中", "已完成", "已跳过"]
    ACTION_RULES = {"开始灌溉": "执行中", "完成灌溉": "已完成", "跳过灌溉": "已跳过"}
    TRANSITIONS = {
        "开始灌溉": ["待执行"],
        "完成灌溉": ["执行中"],
        "跳过灌溉": ["待执行"],
    }
    CLOSED_STATUSES = ["已完成", "已跳过"]
    LINKS = [{"label": "灌溉苗床", "module": "bed", "field": "苗床编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "灌溉单号")
        bed_code = text_of(entry, "苗床编号")
        bed = store.find_by("bed", "苗床编号", bed_code)
        if bed is None:
            reject(f"苗床 {bed_code} 不存在，灌溉单 {code} 无法执行")
        if action == "开始灌溉":
            if bed["status"] != "使用中":
                reject(f"苗床 {bed_code} 当前是「{bed['status']}」，只有使用中才能开始灌溉")
            busy = [row for row in store.where("irrigation", 苗床编号=bed_code)
                    if row["status"] == "执行中" and row["id"] != entry["id"]]
            if busy:
                reject(f"苗床 {bed_code} 上已有执行中的灌溉单 {busy[0]['灌溉单号']}，不能同时开阀")
            if as_float(entry.get("用水量升")) <= 0:
                reject(f"灌溉单 {code} 的用水量升必须大于 0")
            entry["执行状态"] = "执行中"
        elif action == "完成灌溉":
            planned = as_float(entry.get("用水量升"))
            actual = as_float(values.get("实际用水量") or entry.get("实际用水量") or planned)
            if actual <= 0:
                reject(f"灌溉单 {code} 必须回填大于 0 的实际用水量才能完成")
            if actual > planned * OVERRUN_RATIO:
                reject(
                    f"灌溉单 {code} 实际用水 {actual} 升，超过计划 {planned} 升的 "
                    f"{OVERRUN_RATIO:.1f} 倍上限，请先改计划"
                )
            entry["实际用水量"] = actual
            entry["执行状态"] = "已完成"
        elif action == "跳过灌溉":
            reason = str(values.get("跳过原因") or values.get("备注") or entry.get("跳过原因") or "").strip()
            if not reason:
                reject(f"灌溉单 {code} 跳过时必须写明跳过原因")
            entry["跳过原因"] = reason
            entry["执行状态"] = "已跳过"

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("实际用水量", 0)
        entry.setdefault("跳过原因", "")
        entry["执行状态"] = entry["status"]

    def related(self, entry) -> list[dict[str, Any]]:
        bed = store.find_by("bed", "苗床编号", text_of(entry, "苗床编号"))
        if bed is None:
            return []
        return [{
            "module": "bed",
            "label": f"苗床 {bed['苗床编号']}",
            "id": bed["id"],
            "status": bed["status"],
            "summary": f"占用穴盘 {bed['占用穴盘数']} 张",
        }]
