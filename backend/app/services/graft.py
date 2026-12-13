"""嫁接记录领域服务：统计成活率偏低时会为该批次补一张播种单。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, reject, text_of
from app.store import store

# 成活率低于该值就要补播，否则出圃数量不够。
SURVIVAL_FLOOR = 60.0


class GraftService(BaseModuleService):
    MODULE = "graft"
    ENTITY = "嫁接单"
    LIST_FIELDS = ["嫁接单号", "批次编号", "砧木品种", "接穗品种", "操作人", "成活率", "备注"]
    DETAIL_FIELDS = ["补播播种单"]
    REQUIRED_FIELDS = ["嫁接单号", "批次编号", "砧木品种", "接穗品种", "操作人"]
    NUMERIC_FIELDS = ["成活率"]
    STATUS_ORDER = ["待嫁接", "已嫁接", "已统计", "已作废"]
    ACTION_RULES = {"完成嫁接": "已嫁接", "统计成活": "已统计", "作废嫁接": "已作废"}
    TRANSITIONS = {
        "完成嫁接": ["待嫁接"],
        "统计成活": ["已嫁接"],
        "作废嫁接": ["待嫁接", "已嫁接"],
    }
    NEGATIVE_ACTIONS = ["作废嫁接"]
    CLOSED_STATUSES = ["已统计", "已作废"]
    LINKS = [{"label": "嫁接批次", "module": "batch", "field": "批次编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "嫁接单号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("batch", "批次编号", batch_code)
        if batch is None:
            reject(f"批次 {batch_code} 不存在，嫁接单 {code} 无法处理")
        if action == "完成嫁接":
            if text_of(entry, "砧木品种") == text_of(entry, "接穗品种"):
                reject(f"嫁接单 {code} 的砧木品种和接穗品种不能相同")
            if batch["status"] not in ("出苗期", "可移栽"):
                reject(
                    f"批次 {batch_code} 当前是「{batch['status']}」，"
                    "只有出苗期或可移栽的批次才能嫁接"
                )
        elif action == "统计成活":
            rate = as_float(values.get("成活率") or entry.get("成活率"))
            if not 0 <= rate <= 100:
                reject(f"嫁接单 {code} 的成活率必须在 0 到 100 之间")
            entry["成活率"] = rate
            if rate < SURVIVAL_FLOOR:
                tray = next(
                    (row for row in store.where("tray", 批次编号=batch_code)
                     if row["status"] == "已摆放"),
                    None,
                )
                if tray is None:
                    reject(
                        f"嫁接单 {code} 成活率只有 {rate}，需要补播，"
                        f"但批次 {batch_code} 没有在架穴盘可用"
                    )
                order = store.append("sowing", {
                    "status": "待执行",
                    "pending": True,
                    "abnormal": True,
                    "version": 1,
                    "播种单号": f"SOWI-{code.split('-')[-1]}-补",
                    "批次编号": batch_code,
                    "穴盘编号": text_of(tray, "穴盘编号"),
                    "播种粒数": 0,
                    "操作人": text_of(entry, "操作人"),
                    "作业时间": "",
                    "备注": f"嫁接 {code} 成活率 {rate} 触发的补播",
                    "穴盘数量": 1,
                    "实际粒数": 0,
                })
                entry["补播播种单"] = order["播种单号"]
                order["播种粒数"] = as_float(tray.get("规格孔数"))
        elif action == "作废嫁接":
            if text_of(entry, "补播播种单"):
                reject(f"嫁接单 {code} 已触发补播播种单 {entry['补播播种单']}，不能再作废")

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("补播播种单", "")

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is not None:
            result.append({
                "module": "batch",
                "label": f"育苗批次 {batch['批次编号']}",
                "id": batch["id"],
                "status": batch["status"],
                "summary": f"实际 {batch['实际数量']} 株",
            })
        if text_of(entry, "补播播种单"):
            order = store.find_by("sowing", "播种单号", text_of(entry, "补播播种单"))
            if order is not None:
                result.append({
                    "module": "sowing",
                    "label": f"补播播种单 {order['播种单号']}",
                    "id": order["id"],
                    "status": order["status"],
                    "summary": f"计划 {order['播种粒数']} 粒",
                })
        return result
