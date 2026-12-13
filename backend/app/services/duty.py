"""值班交接领域服务：发起交接会带出未解除告警和待巡检单，确认接班会把这些单据转给接班人。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, reject, text_of
from app.store import store


class DutyService(BaseModuleService):
    MODULE = "duty"
    ENTITY = "值班单"
    LIST_FIELDS = ["值班单号", "班次名称", "值守人", "接班人", "交接时间", "遗留事项", "备注"]
    DETAIL_FIELDS = ["接手的告警", "接手的巡检单"]
    REQUIRED_FIELDS = ["值班单号", "班次名称", "值守人", "接班人", "交接时间"]
    STATUS_ORDER = ["待交接", "已交接", "已确认", "已撤回"]
    ACTION_RULES = {"发起交接": "已交接", "确认接班": "已确认", "撤回交接": "已撤回"}
    TRANSITIONS = {
        "发起交接": ["待交接"],
        "确认接班": ["已交接"],
        "撤回交接": ["待交接", "已交接"],
    }
    NEGATIVE_ACTIONS = ["撤回交接"]
    CLOSED_STATUSES = ["已确认", "已撤回"]
    LINKS = [
        {"label": "本班次接手的告警", "module": "alarm", "field": "处理人"},
        {"label": "本班次接手的巡检单", "module": "patrol", "field": "巡检人"},
    ]

    def open_alarms(self) -> list[dict[str, Any]]:
        return [row for row in store.rows("alarm") if row["status"] in ("待处理", "处理中")]

    def waiting_patrols(self) -> list[dict[str, Any]]:
        return [row for row in store.rows("patrol") if row["status"] == "待巡检"]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "值班单号")
        if action == "发起交接":
            if text_of(entry, "值守人") == text_of(entry, "接班人"):
                reject(f"值班单 {code} 的接班人不能和值守人相同")
            alarms = self.open_alarms()
            patrols = self.waiting_patrols()
            items = [row["告警编号"] for row in alarms] + [row["巡检单号"] for row in patrols]
            carried = str(values.get("遗留事项") or entry.get("遗留事项") or "").strip()
            if not carried:
                carried = "、".join(items) if items else "无"
            entry["遗留事项"] = carried
        elif action == "确认接班":
            successor = text_of(entry, "接班人")
            if not operator:
                reject(f"值班单 {code} 确认接班时必须带上接班人")
            if operator != successor:
                reject(f"值班单 {code} 的接班人是 {successor}，{operator} 不能代确认")
            alarms = [row for row in self.open_alarms() if text_of(row, "处理人") == text_of(entry, "值守人")]
            patrols = [row for row in self.waiting_patrols() if text_of(row, "巡检人") == text_of(entry, "值守人")]
            for row in alarms:
                row["处理人"] = successor
                row["version"] = int(row.get("version", 1)) + 1
            for row in patrols:
                row["巡检人"] = successor
                row["version"] = int(row.get("version", 1)) + 1
            entry["接手的告警"] = "、".join(row["告警编号"] for row in alarms)
            entry["接手的巡检单"] = "、".join(row["巡检单号"] for row in patrols)
        elif action == "撤回交接":
            if text_of(entry, "接手的告警") or text_of(entry, "接手的巡检单"):
                reject(f"值班单 {code} 已经把单据转给接班人，不能再撤回")

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("接手的告警", "")
        entry.setdefault("接手的巡检单", "")

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for code in [item for item in text_of(entry, "遗留事项").split("、") if item and item != "无"]:
            alarm = store.find_by("alarm", "告警编号", code)
            if alarm is not None:
                result.append({
                    "module": "alarm",
                    "label": f"告警单 {alarm['告警编号']}",
                    "id": alarm["id"],
                    "status": alarm["status"],
                    "summary": f"{alarm['告警类型']}，处理人 {alarm['处理人']}",
                })
                continue
            patrol = store.find_by("patrol", "巡检单号", code)
            if patrol is not None:
                result.append({
                    "module": "patrol",
                    "label": f"巡检单 {patrol['巡检单号']}",
                    "id": patrol["id"],
                    "status": patrol["status"],
                    "summary": f"巡检人 {patrol['巡检人']}",
                })
        return result
