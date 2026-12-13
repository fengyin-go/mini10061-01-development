"""包装规格领域服务：停用规格要看有没有待交接的出圃单，修订规格会留下新的规格版本。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_int, reject, text_of
from app.store import store


class PackService(BaseModuleService):
    MODULE = "pack"
    ENTITY = "包装规格"
    LIST_FIELDS = ["规格编号", "包装形式", "每箱数量", "标签模板", "维护人", "启用状态", "备注"]
    DETAIL_FIELDS = ["规格版本"]
    REQUIRED_FIELDS = ["规格编号", "包装形式", "每箱数量", "标签模板", "维护人"]
    NUMERIC_FIELDS = ["每箱数量"]
    STATUS_ORDER = ["待启用", "已启用", "已停用"]
    ACTION_RULES = {"启用规格": "已启用", "停用规格": "已停用", "修订规格": "待启用"}
    TRANSITIONS = {
        "启用规格": ["待启用", "已停用"],
        "停用规格": ["已启用"],
        "修订规格": ["已启用", "已停用"],
    }
    NEGATIVE_ACTIONS = ["停用规格"]
    CLOSED_STATUSES = ["已停用"]
    LINKS = [{"label": "引用该规格的出圃单", "module": "ship", "field": "规格编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "规格编号")
        if action == "启用规格":
            if as_int(entry.get("每箱数量")) <= 0:
                reject(f"规格 {code} 的每箱数量必须大于 0 才能启用")
            if not text_of(entry, "标签模板"):
                reject(f"规格 {code} 没有标签模板，不能启用")
            entry["启用状态"] = "已启用"
        elif action == "停用规格":
            waiting = [row for row in store.where("ship", 规格编号=code)
                       if row["status"] == "待交接"]
            if waiting:
                reject(
                    f"规格 {code} 还有 {len(waiting)} 张待交接出圃单"
                    f"（{'、'.join(row['出圃单号'] for row in waiting[:3])}），不能停用"
                )
            entry["启用状态"] = "已停用"
        elif action == "修订规格":
            new_size = as_int(values.get("每箱数量"))
            if new_size <= 0:
                reject(f"规格 {code} 修订时必须给出大于 0 的每箱数量")
            if new_size == as_int(entry.get("每箱数量")):
                reject(f"规格 {code} 的每箱数量没有变化，无需修订")
            entry["每箱数量"] = new_size
            entry["规格版本"] = as_int(entry.get("规格版本"), 1) + 1
            entry["启用状态"] = "待启用"

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("规格版本", 1)
        entry["启用状态"] = entry["status"]

    def related(self, entry) -> list[dict[str, Any]]:
        return [
            {
                "module": "ship",
                "label": f"出圃单 {row['出圃单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"出圃 {row['出圃数量']} 株，{row['箱数']} 箱",
            }
            for row in store.where("ship", 规格编号=text_of(entry, "规格编号"))
        ]
