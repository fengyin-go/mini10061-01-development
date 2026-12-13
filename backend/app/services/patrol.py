"""巡检记录领域服务：提交巡检时若问题类别是病害，会给该苗床上的每个批次生成病害单。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, reject, text_of
from app.store import store

PROBLEM_KINDS = ("无", "环境", "病害", "设备")


class PatrolService(BaseModuleService):
    MODULE = "patrol"
    ENTITY = "巡检单"
    LIST_FIELDS = ["巡检单号", "苗床编号", "巡检人", "巡检时间", "发现问题", "处理建议", "备注"]
    DETAIL_FIELDS = ["问题类别", "复核人", "来源告警", "已上报病害单"]
    REQUIRED_FIELDS = ["巡检单号", "苗床编号", "巡检人", "巡检时间"]
    STATUS_ORDER = ["待巡检", "已巡检", "已复核", "已撤回"]
    ACTION_RULES = {"提交巡检": "已巡检", "提交复核": "已复核", "撤回巡检": "已撤回"}
    TRANSITIONS = {
        "提交巡检": ["待巡检"],
        "提交复核": ["已巡检"],
        "撤回巡检": ["待巡检", "已巡检"],
    }
    NEGATIVE_ACTIONS = ["撤回巡检"]
    CLOSED_STATUSES = ["已复核", "已撤回"]
    LINKS = [
        {"label": "巡检苗床", "module": "bed", "field": "苗床编号"},
        {"label": "巡检上报的病害单", "module": "disease", "field": "来源巡检单"},
    ]

    def batches_on_bed(self, bed_code: str) -> list[str]:
        codes: list[str] = []
        for row in store.where("tray", 所在苗床=bed_code):
            code = text_of(row, "批次编号")
            if code and code not in codes:
                codes.append(code)
        return codes

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "巡检单号")
        bed_code = text_of(entry, "苗床编号")
        if action == "提交巡检":
            bed = store.find_by("bed", "苗床编号", bed_code)
            if bed is None:
                reject(f"苗床 {bed_code} 不存在，巡检单 {code} 无法提交")
            kind = str(values.get("问题类别") or entry.get("问题类别") or "无").strip()
            if kind not in PROBLEM_KINDS:
                reject(f"巡检单 {code} 的问题类别必须是{'、'.join(PROBLEM_KINDS)}之一")
            entry["问题类别"] = kind
            finding = str(values.get("发现问题") or entry.get("发现问题") or "").strip()
            if kind != "无" and not finding:
                reject(f"巡检单 {code} 的问题类别是「{kind}」，必须写明发现问题")
            if kind == "无":
                entry["发现问题"] = "无"
            if kind == "病害":
                batches = self.batches_on_bed(bed_code)
                if not batches:
                    reject(f"苗床 {bed_code} 上没有绑定任何育苗批次，无处上报病害")
                created: list[str] = []
                for batch_code in batches:
                    case = store.append("disease", {
                        "status": "待诊断",
                        "pending": True,
                        "abnormal": True,
                        "version": 1,
                        "病害单号": f"DISE-{store.next_id('disease'):04d}",
                        "批次编号": batch_code,
                        "病害名称": finding,
                        "发病面积": 0,
                        "上报人": text_of(entry, "巡检人"),
                        "处置方案": "",
                        "备注": f"由巡检 {code} 上报",
                        "来源巡检单": code,
                        "复核人": "",
                    })
                    created.append(case["病害单号"])
                    batch = store.find_by("batch", "批次编号", batch_code)
                    if batch is not None:
                        batch["病害隔离"] = True
                entry["已上报病害单"] = "、".join(created)
        elif action == "提交复核":
            if not operator:
                reject(f"巡检单 {code} 提交复核时必须带上复核人")
            if operator == text_of(entry, "巡检人"):
                reject(f"巡检单 {code} 的复核人不能和巡检人 {operator} 是同一个人")
            entry["复核人"] = operator
        elif action == "撤回巡检":
            reported = [row for row in store.where("disease", 来源巡检单=code)]
            if reported:
                reject(
                    f"巡检单 {code} 已上报病害单 "
                    f"{'、'.join(row['病害单号'] for row in reported[:3])}，需先处置才能撤回"
                )

    def after_create(self, entry, snapshot) -> None:
        for field, default in (
            ("问题类别", "无"), ("复核人", ""), ("来源告警", ""), ("已上报病害单", ""),
        ):
            entry.setdefault(field, default)

    def related(self, entry) -> list[dict[str, Any]]:
        return [
            {
                "module": "disease",
                "label": f"病害单 {row['病害单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"批次 {row['批次编号']}，发病面积 {row['发病面积']}",
            }
            for row in store.where("disease", 来源巡检单=text_of(entry, "巡检单号"))
        ]
