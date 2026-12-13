"""环境告警领域服务：接手要抢在别人之前，解除要求来源读数已有结论，升级会派出一张巡检单。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, reject, text_of
from app.store import store


class AlarmService(BaseModuleService):
    MODULE = "alarm"
    ENTITY = "告警单"
    LIST_FIELDS = ["告警编号", "读数编号", "告警类型", "触发阈值", "处理人", "处理时限", "备注"]
    DETAIL_FIELDS = ["来源读数状态", "升级巡检单"]
    REQUIRED_FIELDS = ["告警编号", "读数编号", "告警类型", "触发阈值", "处理时限"]
    STATUS_ORDER = ["待处理", "处理中", "已解除", "已升级"]
    ACTION_RULES = {"接手处理": "处理中", "解除告警": "已解除", "升级告警": "已升级"}
    TRANSITIONS = {
        "接手处理": ["待处理"],
        "解除告警": ["处理中"],
        "升级告警": ["待处理", "处理中"],
    }
    CLOSED_STATUSES = ["已解除", "已升级"]
    LINKS = [
        {"label": "来源环境读数", "module": "climate", "field": "读数编号"},
        {"label": "升级派出的巡检单", "module": "patrol", "field": "来源告警"},
    ]

    def source_reading(self, entry: dict[str, Any]) -> dict[str, Any] | None:
        return store.find_by("climate", "读数编号", text_of(entry, "读数编号"))

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "告警编号")
        reading = self.source_reading(entry)
        if reading is None:
            reject(f"告警单 {code} 的来源读数 {text_of(entry, '读数编号')} 不存在")
        if action == "接手处理":
            if not operator:
                reject(f"告警单 {code} 接手时必须带上处理人")
            current = text_of(entry, "处理人")
            if current and current != operator:
                reject(f"告警单 {code} 已由 {current} 接手，{operator} 不能重复接手")
            entry["处理人"] = operator
        elif action == "解除告警":
            if reading["status"] not in ("已确认", "已丢弃"):
                reject(
                    f"告警单 {code} 的来源读数 {reading['读数编号']} 还是「{reading['status']}」，"
                    "读数没有结论前不能解除告警"
                )
            entry["来源读数状态"] = reading["status"]
        elif action == "升级告警":
            if text_of(entry, "升级巡检单"):
                reject(f"告警单 {code} 已经升级派过巡检单 {entry['升级巡检单']}")
            patrol = store.append("patrol", {
                "status": "待巡检",
                "pending": True,
                "abnormal": True,
                "version": 1,
                "巡检单号": f"PATR-{store.next_id('patrol'):04d}",
                "苗床编号": text_of(reading, "苗床编号"),
                "巡检人": text_of(entry, "处理人"),
                "巡检时间": text_of(reading, "采集时间")[:10],
                "发现问题": f"{text_of(entry, '告警类型')}持续未解除",
                "处理建议": "现场复核并记录处置结果",
                "问题类别": "环境",
                "备注": f"由告警 {code} 升级",
                "复核人": "",
                "来源告警": code,
            })
            entry["升级巡检单"] = patrol["巡检单号"]

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("来源读数状态", "")
        entry.setdefault("升级巡检单", "")

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        reading = self.source_reading(entry)
        if reading is not None:
            result.append({
                "module": "climate",
                "label": f"环境读数 {reading['读数编号']}",
                "id": reading["id"],
                "status": reading["status"],
                "summary": f"温度 {reading['温度数值']} 度，湿度 {reading['湿度数值']}",
            })
        for row in store.where("patrol", 来源告警=text_of(entry, "告警编号")):
            result.append({
                "module": "patrol",
                "label": f"巡检单 {row['巡检单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": row.get("发现问题", ""),
            })
        return result
