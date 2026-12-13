"""出圃交接领域服务：发起交接要同时满足炼苗、检测、分级和病害四道准入，签收会生成追溯码。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, reject, text_of
from app.store import store

OPEN_DISEASE = ("待诊断", "已确诊", "处置中")


class ShipService(BaseModuleService):
    MODULE = "ship"
    ENTITY = "出圃单"
    LIST_FIELDS = ["出圃单号", "批次编号", "规格编号", "出圃数量", "接收人", "交接时间", "备注"]
    DETAIL_FIELDS = ["箱数", "拒收原因", "追溯码"]
    REQUIRED_FIELDS = ["出圃单号", "批次编号", "规格编号", "出圃数量", "接收人", "交接时间"]
    NUMERIC_FIELDS = ["出圃数量"]
    STATUS_ORDER = ["待交接", "已交接", "已签收", "已拒收"]
    ACTION_RULES = {"发起交接": "已交接", "确认签收": "已签收", "登记拒收": "已拒收"}
    TRANSITIONS = {
        "发起交接": ["待交接"],
        "确认签收": ["已交接"],
        "登记拒收": ["待交接", "已交接"],
    }
    NEGATIVE_ACTIONS = ["登记拒收"]
    CLOSED_STATUSES = ["已签收", "已拒收"]
    LINKS = [
        {"label": "出圃批次", "module": "batch", "field": "批次编号"},
        {"label": "包装规格", "module": "pack", "field": "规格编号"},
        {"label": "随货追溯码", "module": "trace", "field": "出圃单号"},
    ]

    def reviewed_grade(self, batch_code: str) -> int:
        return sum(
            as_int(row.get("合格数量"))
            for row in store.where("grade", 批次编号=batch_code)
            if row["status"] == "已复核"
        )

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "出圃单号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("batch", "批次编号", batch_code)
        if batch is None:
            reject(f"批次 {batch_code} 不存在，出圃单 {code} 无法处理")
        if action == "发起交接":
            if not batch.get("已炼苗"):
                reject(f"批次 {batch_code} 还没有结束炼苗，不能发起出圃交接")
            if batch.get("检测未通过"):
                reject(f"批次 {batch_code} 的检测结果不合格，不能发起出圃交接")
            open_cases = [row for row in store.where("disease", 批次编号=batch_code)
                          if row["status"] in OPEN_DISEASE]
            if open_cases:
                reject(f"批次 {batch_code} 还有 {len(open_cases)} 张未结案病害单，不能发起出圃交接")
            spec = store.find_by("pack", "规格编号", text_of(entry, "规格编号"))
            if spec is None:
                reject(f"包装规格 {text_of(entry, '规格编号')} 不存在")
            if spec["status"] != "已启用":
                reject(f"包装规格 {spec['规格编号']} 当前是「{spec['status']}」，只有已启用才能出圃")
            quantity = as_int(entry.get("出圃数量"))
            if quantity <= 0:
                reject(f"出圃单 {code} 的出圃数量必须大于 0")
            allowance = self.reviewed_grade(batch_code) - as_int(batch.get("已出圃数量"))
            if quantity > allowance:
                reject(
                    f"出圃单 {code} 要出圃 {quantity} 株，批次 {batch_code} 已复核分级只剩 "
                    f"{max(0, allowance)} 株可出圃"
                )
            per_box = max(1, as_int(spec.get("每箱数量")))
            entry["箱数"] = -(-quantity // per_box)
            batch["已出圃数量"] = as_int(batch.get("已出圃数量")) + quantity
        elif action == "确认签收":
            if not operator:
                reject(f"出圃单 {code} 签收时必须带上签收人")
            if operator != text_of(entry, "接收人"):
                reject(
                    f"出圃单 {code} 的接收人是 {text_of(entry, '接收人')}，"
                    f"{operator} 不能代签"
                )
            trace = store.find_by("trace", "出圃单号", code)
            if trace is None:
                trace = store.append("trace", {
                    "status": "待生成",
                    "pending": True,
                    "abnormal": False,
                    "version": 1,
                    "追溯码": "",
                    "批次编号": batch_code,
                    "出圃单号": code,
                    "生成时间": text_of(entry, "交接时间"),
                    "生成人": operator,
                    "扫码次数": 0,
                    "备注": f"由出圃单 {code} 签收生成",
                })
            if trace["status"] != "已生成":
                trace["追溯码"] = f"SH-{code}"
                trace["生成时间"] = text_of(entry, "交接时间")
                trace["生成人"] = operator
                trace["status"] = "已生成"
                trace["pending"] = False
                trace["version"] = as_int(trace.get("version"), 1) + 1
            entry["追溯码"] = trace["追溯码"]
            batch["status"] = "已出圃"
            batch["pending"] = False
            batch["version"] = as_int(batch.get("version"), 1) + 1
        elif action == "登记拒收":
            reason = str(values.get("拒收原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"出圃单 {code} 登记拒收时必须写明拒收原因")
            entry["拒收原因"] = reason
            batch["已出圃数量"] = max(
                0, as_int(batch.get("已出圃数量")) - as_int(entry.get("出圃数量")))
            trace = store.find_by("trace", "出圃单号", code)
            if trace is not None and trace["status"] == "已生成":
                trace["status"] = "已作废"
                trace["pending"] = False
                trace["abnormal"] = True
                trace["version"] = as_int(trace.get("version"), 1) + 1

    def after_create(self, entry, snapshot) -> None:
        for field, default in (("箱数", 0), ("拒收原因", ""), ("追溯码", "")):
            entry.setdefault(field, default)

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for module, field, label in (
            ("batch", "批次编号", "育苗批次"),
            ("pack", "规格编号", "包装规格"),
            ("trace", "出圃单号", "追溯码"),
        ):
            for row in store.where(module, **{field: text_of(entry, field)}):
                result.append({
                    "module": module,
                    "label": f"{label} {row.get(field) or row['id']}",
                    "id": row["id"],
                    "status": row["status"],
                    "summary": row.get("备注", ""),
                })
        return result
