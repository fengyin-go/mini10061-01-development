"""种植计划领域服务：下达计划时按计划批次数生成育苗批次，完结计划要求全部批次已出圃。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, as_int, reject, text_of
from app.store import store

# 每平米育苗面积按 400 株折算成批次目标数量。
DENSITY_PER_SQM = 400


class PlanService(BaseModuleService):
    MODULE = "plan"
    ENTITY = "种植计划"
    LIST_FIELDS = ["计划编号", "作物名称", "计划面积", "计划批次", "制定人", "执行进度", "备注"]
    DETAIL_FIELDS = ["已排产批次", "已出圃批次"]
    REQUIRED_FIELDS = ["计划编号", "作物名称", "计划面积", "计划批次", "制定人"]
    NUMERIC_FIELDS = ["计划面积", "计划批次"]
    STATUS_ORDER = ["草稿", "已下达", "执行中", "已完结"]
    ACTION_RULES = {"下达计划": "已下达", "标记执行": "执行中", "完结计划": "已完结"}
    TRANSITIONS = {
        "下达计划": ["草稿"],
        "标记执行": ["已下达", "执行中"],
        "完结计划": ["执行中"],
    }
    CLOSED_STATUSES = ["已完结"]
    LINKS = [{"label": "本计划下的育苗批次", "module": "batch", "field": "来源计划"}]

    def batches_of(self, plan_code: str) -> list[dict[str, Any]]:
        return store.where("batch", 来源计划=plan_code)

    def refresh_progress(self, entry: dict[str, Any]) -> None:
        batches = self.batches_of(text_of(entry, "计划编号"))
        shipped = sum(1 for row in batches if row["status"] == "已出圃")
        entry["已排产批次"] = len(batches)
        entry["已出圃批次"] = shipped
        entry["执行进度"] = f"已排产 {len(batches)} 批，已出圃 {shipped} 批"

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "计划编号")
        if action == "下达计划":
            area = as_float(entry.get("计划面积"))
            count = as_int(entry.get("计划批次"))
            if area <= 0:
                reject("计划面积必须大于 0 平米才能下达")
            if count <= 0:
                reject("计划批次必须是不小于 1 的整数才能下达")
            if self.batches_of(code):
                reject(f"计划 {code} 已经排产过批次，不能重复下达")
            target = round(area * DENSITY_PER_SQM / count)
            for index in range(1, count + 1):
                store.append("batch", {
                    "status": "播种中",
                    "pending": True,
                    "abnormal": False,
                    "version": 1,
                    "批次编号": f"{code}-B{index:02d}",
                    "作物名称": text_of(entry, "作物名称"),
                    "播种日期": "",
                    "计划出圃日": "",
                    "负责人": text_of(entry, "制定人"),
                    "目标数量": target,
                    "备注": f"由计划 {code} 下达排产",
                    "来源计划": code,
                    "实际数量": 0,
                    "已移栽数量": 0,
                    "已出圃数量": 0,
                    "已炼苗": False,
                    "检测未通过": False,
                    "病害隔离": False,
                })
            self.refresh_progress(entry)
        elif action == "标记执行":
            batches = self.batches_of(code)
            if not batches:
                reject(f"计划 {code} 还没有排产任何育苗批次，无法标记执行")
            if all(row["status"] == "播种中" for row in batches):
                reject("本计划下的批次都还在播种中，至少要有一批进入出苗期才能标记执行")
            self.refresh_progress(entry)
        elif action == "完结计划":
            batches = self.batches_of(code)
            if not batches:
                reject(f"计划 {code} 没有关联批次，不能完结")
            pending = [row["批次编号"] for row in batches if row["status"] != "已出圃"]
            if pending:
                reject(f"还有 {len(pending)} 个批次未出圃（{'、'.join(pending[:3])}），不能完结计划")
            self.refresh_progress(entry)

    def after_create(self, entry, snapshot) -> None:
        entry["已排产批次"] = 0
        entry["已出圃批次"] = 0

    def related(self, entry) -> list[dict[str, Any]]:
        return [
            {
                "module": "batch",
                "label": f"育苗批次 {row['批次编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"目标 {row['目标数量']} 株，实际 {row['实际数量']} 株",
            }
            for row in self.batches_of(text_of(entry, "计划编号"))
        ]
