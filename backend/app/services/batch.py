"""育苗批次领域服务：三个动作分别消费播种单、巡检复核和出圃签收的确认结果。

登记播种要看到本批次至少一张已完成的播种单；标记可移栽要没有未结案的病害单，
并且本批次所在苗床至少有一张已复核的巡检单；办理出圃要有一张已签收的出圃单。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, reject, text_of
from app.store import store

OPEN_DISEASE = ("待诊断", "已确诊", "处置中")


class BatchService(BaseModuleService):
    MODULE = "batch"
    ENTITY = "育苗批次"
    LIST_FIELDS = ["批次编号", "作物名称", "播种日期", "计划出圃日", "负责人", "目标数量", "备注"]
    DETAIL_FIELDS = ["来源计划", "实际数量", "已移栽数量", "已出圃数量", "已炼苗", "检测未通过", "病害隔离"]
    REQUIRED_FIELDS = ["批次编号", "作物名称", "播种日期", "负责人", "目标数量"]
    NUMERIC_FIELDS = ["目标数量"]
    STATUS_ORDER = ["播种中", "出苗期", "可移栽", "已出圃"]
    ACTION_RULES = {"登记播种": "出苗期", "标记可移栽": "可移栽", "办理出圃": "已出圃"}
    TRANSITIONS = {"登记播种": ["播种中"], "标记可移栽": ["出苗期"], "办理出圃": ["可移栽"]}
    CLOSED_STATUSES = ["已出圃"]
    LINKS = [
        {"label": "本批次的穴盘", "module": "tray", "field": "批次编号"},
        {"label": "本批次的播种单", "module": "sowing", "field": "批次编号"},
        {"label": "本批次的病害单", "module": "disease", "field": "批次编号"},
    ]

    def beds_of(self, code: str) -> set[str]:
        return {
            text_of(row, "所在苗床")
            for row in store.where("tray", 批次编号=code)
            if text_of(row, "所在苗床")
        }

    def refresh_isolation(self, code: str) -> None:
        batch = store.find_by("batch", "批次编号", code)
        if batch is None:
            return
        batch["病害隔离"] = any(
            row["status"] in OPEN_DISEASE for row in store.where("disease", 批次编号=code)
        )

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "批次编号")
        if action == "登记播种":
            done = [row for row in store.where("sowing", 批次编号=code) if row["status"] == "已完成"]
            if not done:
                reject(f"批次 {code} 还没有已完成的播种单，不能登记播种")
            sown = sum(as_int(row.get("实际粒数")) for row in done)
            if sown <= 0:
                reject(f"批次 {code} 的播种单没有回填实际粒数，不能登记播种")
            entry["实际数量"] = sown
        elif action == "标记可移栽":
            open_cases = [row for row in store.where("disease", 批次编号=code)
                          if row["status"] in OPEN_DISEASE]
            if open_cases:
                reject(
                    f"批次 {code} 还有 {len(open_cases)} 张未结案病害单"
                    f"（{'、'.join(row['病害单号'] for row in open_cases[:3])}），不能标记可移栽"
                )
            beds = self.beds_of(code)
            reviewed = [
                row for row in store.rows("patrol")
                if row["status"] == "已复核" and text_of(row, "苗床编号") in beds
            ]
            if not reviewed:
                reject(
                    f"批次 {code} 所在的苗床（{'、'.join(sorted(beds)) or '未摆放穴盘'}）"
                    "还没有已复核的巡检单，不能标记可移栽"
                )
            entry["病害隔离"] = False
        elif action == "办理出圃":
            signed = [row for row in store.where("ship", 批次编号=code) if row["status"] == "已签收"]
            if not signed:
                reject(f"批次 {code} 还没有已签收的出圃单，不能办理出圃")
            entry["已出圃数量"] = sum(as_int(row.get("出圃数量")) for row in signed)

    def after_create(self, entry, snapshot) -> None:
        for field, default in (
            ("来源计划", ""), ("实际数量", 0), ("已移栽数量", 0), ("已出圃数量", 0),
            ("已炼苗", False), ("检测未通过", False), ("病害隔离", False),
        ):
            entry.setdefault(field, default)

    def related(self, entry) -> list[dict[str, Any]]:
        code = text_of(entry, "批次编号")
        result: list[dict[str, Any]] = []
        for module, field, label in (
            ("tray", "批次编号", "穴盘"),
            ("sowing", "批次编号", "播种单"),
            ("disease", "批次编号", "病害单"),
            ("transplant", "批次编号", "移栽单"),
            ("harden", "批次编号", "炼苗单"),
            ("sample", "批次编号", "检测样"),
            ("grade", "批次编号", "分级单"),
            ("ship", "批次编号", "出圃单"),
        ):
            for row in store.where(module, **{field: code}):
                result.append({
                    "module": module,
                    "label": f"{label} {row['id']}",
                    "id": row["id"],
                    "status": row["status"],
                    "summary": row.get("备注", ""),
                })
        return result
