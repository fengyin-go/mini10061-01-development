"""追溯码领域服务：一张出圃单同时只能有一个生效的追溯码，已签收的出圃单不能作废追溯码。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, reject, text_of
from app.store import store


class TraceService(BaseModuleService):
    MODULE = "trace"
    ENTITY = "追溯码"
    LIST_FIELDS = ["追溯码", "批次编号", "出圃单号", "生成时间", "生成人", "扫码次数", "备注"]
    DETAIL_FIELDS = ["生成次数"]
    REQUIRED_FIELDS = ["批次编号", "出圃单号"]
    STATUS_ORDER = ["待生成", "已生成", "已作废"]
    ACTION_RULES = {"生成追溯码": "已生成", "作废追溯码": "已作废", "重新生成": "已生成"}
    TRANSITIONS = {
        "生成追溯码": ["待生成"],
        "作废追溯码": ["已生成"],
        "重新生成": ["已作废"],
    }
    NEGATIVE_ACTIONS = ["作废追溯码"]
    CLOSED_STATUSES = ["已作废"]
    LINKS = [{"label": "对应出圃单", "module": "ship", "field": "出圃单号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "出圃单号")
        order = store.find_by("ship", "出圃单号", code)
        if order is None:
            reject(f"出圃单 {code} 不存在，追溯码无法处理")
        if action in ("生成追溯码", "重新生成"):
            if order["status"] not in ("已交接", "已签收"):
                reject(f"出圃单 {code} 当前是「{order['status']}」，只有已交接或已签收才能生成追溯码")
            live = [row for row in store.where("trace", 出圃单号=code)
                    if row["status"] == "已生成" and row["id"] != entry["id"]]
            if live:
                reject(f"出圃单 {code} 已有生效追溯码 {live[0]['追溯码']}，不能重复生成")
            count = as_int(entry.get("生成次数"), 0) + 1
            entry["生成次数"] = count
            entry["追溯码"] = f"SH-{code}" if count == 1 else f"SH-{code}-{count}"
            entry["生成人"] = operator or text_of(order, "接收人")
            entry["生成时间"] = text_of(order, "交接时间")
            entry["扫码次数"] = 0
        elif action == "作废追溯码":
            if order["status"] == "已签收":
                reject(f"出圃单 {code} 已经签收，追溯码 {text_of(entry, '追溯码')} 不能作废")
            entry["扫码次数"] = 0

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("生成次数", 0)

    def related(self, entry) -> list[dict[str, Any]]:
        order = store.find_by("ship", "出圃单号", text_of(entry, "出圃单号"))
        if order is None:
            return []
        return [{
            "module": "ship",
            "label": f"出圃单 {order['出圃单号']}",
            "id": order["id"],
            "status": order["status"],
            "summary": f"出圃 {order['出圃数量']} 株，接收人 {order['接收人']}",
        }]
