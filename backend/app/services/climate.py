"""环境读数领域服务：标记超限会按阈值生成告警单，丢弃读数要求关联告警已经解除。"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.services.base import BaseModuleService, as_float, reject, text_of
from app.store import store

# 温室育苗阶段的温度与湿度阈值，超出任意一项就值得生成告警。
TEMPERATURE_HIGH = 32.0
TEMPERATURE_LOW = 12.0
HUMIDITY_HIGH = 85.0
HUMIDITY_LOW = 30.0
ALARM_WINDOW_HOURS = 2


def classify_breach(temperature: float, humidity: float) -> tuple[str, str] | None:
    if temperature > TEMPERATURE_HIGH:
        return "高温", f"{temperature}"
    if temperature < TEMPERATURE_LOW:
        return "低温", f"{temperature}"
    if humidity > HUMIDITY_HIGH:
        return "高湿", f"{humidity}"
    if humidity < HUMIDITY_LOW:
        return "低湿", f"{humidity}"
    return None


class ClimateService(BaseModuleService):
    MODULE = "climate"
    ENTITY = "环境读数"
    LIST_FIELDS = ["读数编号", "苗床编号", "温度数值", "湿度数值", "采集时间", "采集设备", "备注"]
    DETAIL_FIELDS = ["超限类型", "关联告警"]
    REQUIRED_FIELDS = ["读数编号", "苗床编号", "温度数值", "湿度数值", "采集时间", "采集设备"]
    NUMERIC_FIELDS = ["温度数值", "湿度数值"]
    STATUS_ORDER = ["待确认", "已确认", "超限", "已丢弃"]
    ACTION_RULES = {"确认读数": "已确认", "标记超限": "超限", "丢弃读数": "已丢弃"}
    TRANSITIONS = {
        "确认读数": ["待确认"],
        "标记超限": ["待确认", "已确认"],
        "丢弃读数": ["待确认", "超限"],
    }
    NEGATIVE_ACTIONS = ["标记超限"]
    CLOSED_STATUSES = ["已确认", "已丢弃"]
    LINKS = [
        {"label": "读数苗床", "module": "bed", "field": "苗床编号"},
        {"label": "读数触发的告警", "module": "alarm", "field": "读数编号"},
    ]

    def duty_watcher(self) -> str:
        for row in store.rows("duty"):
            if row["status"] in ("待交接", "已交接") and text_of(row, "值守人"):
                return text_of(row, "值守人")
        return ""

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "读数编号")
        temperature = as_float(entry.get("温度数值"))
        humidity = as_float(entry.get("湿度数值"))
        if not -20 <= temperature <= 60:
            reject(f"读数 {code} 的温度 {temperature} 度不在温室可采集范围内")
        if not 0 <= humidity <= 100:
            reject(f"读数 {code} 的湿度 {humidity} 不在 0 到 100 之间")
        if action == "标记超限":
            breach = classify_breach(temperature, humidity)
            if breach is None:
                reject(
                    f"读数 {code} 的温度 {temperature} 度、湿度 {humidity} 都没有超出阈值，"
                    "不能标记超限"
                )
            existing = [row for row in store.where("alarm", 读数编号=code)
                        if row["status"] in ("待处理", "处理中")]
            if existing:
                reject(f"读数 {code} 已经有未结束的告警单 {existing[0]['告警编号']}，不要重复生成")
            kind, threshold = breach
            entry["超限类型"] = kind
            bed = store.find_by("bed", "苗床编号", text_of(entry, "苗床编号"))
            handler = self.duty_watcher() or (text_of(bed, "负责人") if bed else "")
            try:
                deadline = (
                    datetime.fromisoformat(text_of(entry, "采集时间"))
                    + timedelta(hours=ALARM_WINDOW_HOURS)
                ).isoformat(timespec="minutes")
            except ValueError:
                deadline = text_of(entry, "采集时间")
            alarm = store.append("alarm", {
                "status": "待处理",
                "pending": True,
                "abnormal": True,
                "version": 1,
                "告警编号": f"ALAR-{store.next_id('alarm'):04d}",
                "读数编号": code,
                "告警类型": kind,
                "触发阈值": threshold,
                "处理人": handler,
                "处理时限": deadline,
                "备注": f"由读数 {code} 触发",
                "来源读数状态": "超限",
            })
            entry["关联告警"] = alarm["告警编号"]
        elif action == "丢弃读数":
            open_alarms = [row for row in store.where("alarm", 读数编号=code)
                           if row["status"] in ("待处理", "处理中")]
            if open_alarms:
                reject(
                    f"读数 {code} 还有未解除的告警单 {open_alarms[0]['告警编号']}，"
                    "必须先解除告警才能丢弃读数"
                )
            reason = str(values.get("丢弃原因") or values.get("备注") or "").strip()
            if not reason:
                reject(f"读数 {code} 丢弃时必须写明原因")
            entry["备注"] = reason

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("超限类型", "")
        entry.setdefault("关联告警", "")

    def related(self, entry) -> list[dict[str, Any]]:
        return [
            {
                "module": "alarm",
                "label": f"告警单 {row['告警编号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"{row['告警类型']}，阈值 {row['触发阈值']}",
            }
            for row in store.where("alarm", 读数编号=text_of(entry, "读数编号"))
        ]
