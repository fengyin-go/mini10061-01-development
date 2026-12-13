"""苗床分区领域服务：休耕和停用都要先清空苗床上的穴盘、灌溉单和未解除的告警。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, reject, text_of
from app.store import store


class BedService(BaseModuleService):
    MODULE = "bed"
    ENTITY = "苗床"
    LIST_FIELDS = ["苗床编号", "温室名称", "面积平米", "朝向", "负责人", "启用状态", "备注"]
    DETAIL_FIELDS = ["占用穴盘数"]
    REQUIRED_FIELDS = ["苗床编号", "温室名称", "面积平米", "负责人"]
    NUMERIC_FIELDS = ["面积平米"]
    STATUS_ORDER = ["待启用", "使用中", "休耕中", "已停用"]
    ACTION_RULES = {"启用苗床": "使用中", "转入休耕": "休耕中", "停用苗床": "已停用"}
    TRANSITIONS = {
        "启用苗床": ["待启用", "休耕中"],
        "转入休耕": ["使用中"],
        "停用苗床": ["使用中", "休耕中"],
    }
    NEGATIVE_ACTIONS = ["停用苗床"]
    CLOSED_STATUSES = ["已停用"]
    LINKS = [
        {"label": "苗床上的穴盘", "module": "tray", "field": "所在苗床"},
        {"label": "苗床的灌溉单", "module": "irrigation", "field": "苗床编号"},
    ]

    def recount(self, code: str) -> None:
        bed = store.find_by("bed", "苗床编号", code)
        if bed is None:
            return
        bed["占用穴盘数"] = sum(
            1 for row in store.where("tray", 所在苗床=code) if row["status"] == "已摆放"
        )

    def open_alarms(self, code: str) -> list[dict[str, Any]]:
        readings = {text_of(row, "读数编号") for row in store.where("climate", 苗床编号=code)}
        return [
            row for row in store.rows("alarm")
            if row["status"] in ("待处理", "处理中") and text_of(row, "读数编号") in readings
        ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "苗床编号")
        if action == "启用苗床":
            if as_float(entry.get("面积平米")) <= 0:
                reject(f"苗床 {code} 的面积平米必须大于 0 才能启用")
            entry["启用状态"] = "使用中"
        elif action == "转入休耕":
            placed = [row for row in store.where("tray", 所在苗床=code) if row["status"] == "已摆放"]
            if placed:
                reject(
                    f"苗床 {code} 上还有 {len(placed)} 张已摆放穴盘"
                    f"（{'、'.join(row['穴盘编号'] for row in placed[:3])}），不能转入休耕"
                )
            running = [
                row for row in store.where("irrigation", 苗床编号=code)
                if row["status"] in ("待执行", "执行中")
            ]
            if running:
                reject(
                    f"苗床 {code} 还有 {len(running)} 张未结束的灌溉单"
                    f"（{'、'.join(row['灌溉单号'] for row in running[:3])}），不能转入休耕"
                )
            entry["启用状态"] = "休耕中"
        elif action == "停用苗床":
            occupied = [
                row for row in store.where("tray", 所在苗床=code)
                if row["status"] not in ("已清空", "已报废")
            ]
            if occupied:
                reject(
                    f"苗床 {code} 上还有 {len(occupied)} 张未清空或报废的穴盘，不能停用"
                )
            alarms = self.open_alarms(code)
            if alarms:
                reject(
                    f"苗床 {code} 还有 {len(alarms)} 条未解除告警"
                    f"（{'、'.join(row['告警编号'] for row in alarms[:3])}），不能停用"
                )
            entry["启用状态"] = "已停用"
        self.recount(code)

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("占用穴盘数", 0)
        entry["启用状态"] = entry["status"]

    def related(self, entry) -> list[dict[str, Any]]:
        code = text_of(entry, "苗床编号")
        result: list[dict[str, Any]] = []
        for module, field, label in (
            ("tray", "所在苗床", "穴盘"),
            ("irrigation", "苗床编号", "灌溉单"),
            ("patrol", "苗床编号", "巡检单"),
            ("climate", "苗床编号", "环境读数"),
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
