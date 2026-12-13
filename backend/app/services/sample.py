"""抽样检测领域服务：登记不合格结果会挡住该批次出圃，并允许发起一次复检。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, reject, text_of
from app.store import store

FAIL_RESULT = "不合格"
PASS_RESULT = "合格"


class SampleService(BaseModuleService):
    MODULE = "sample"
    ENTITY = "检测样"
    LIST_FIELDS = ["样品编号", "批次编号", "检测项目", "取样部位", "送检人", "检测结果", "备注"]
    DETAIL_FIELDS = ["复检样品"]
    REQUIRED_FIELDS = ["样品编号", "批次编号", "检测项目", "取样部位", "送检人"]
    STATUS_ORDER = ["待送检", "检测中", "已出结果", "已复检"]
    ACTION_RULES = {"送检样品": "检测中", "登记结果": "已出结果", "发起复检": "已复检"}
    TRANSITIONS = {
        "送检样品": ["待送检"],
        "登记结果": ["检测中"],
        "发起复检": ["已出结果"],
    }
    NEGATIVE_ACTIONS = []
    CLOSED_STATUSES = ["已出结果", "已复检"]
    LINKS = [{"label": "送检批次", "module": "batch", "field": "批次编号"}]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "样品编号")
        batch_code = text_of(entry, "批次编号")
        batch = store.find_by("batch", "批次编号", batch_code)
        if batch is None:
            reject(f"批次 {batch_code} 不存在，检测样 {code} 无法处理")
        if action == "送检样品":
            project = text_of(entry, "检测项目")
            busy = [
                row for row in store.where("sample", 批次编号=batch_code)
                if row["status"] == "检测中" and text_of(row, "检测项目") == project
                and row["id"] != entry["id"]
            ]
            if busy:
                reject(f"批次 {batch_code} 的「{project}」已有检测中的样品 {busy[0]['样品编号']}")
        elif action == "登记结果":
            result = str(values.get("检测结果") or entry.get("检测结果") or "").strip()
            if not result:
                reject(f"检测样 {code} 登记结果时必须写明检测结果")
            entry["检测结果"] = result
            batch["检测未通过"] = result == FAIL_RESULT
        elif action == "发起复检":
            if text_of(entry, "检测结果") != FAIL_RESULT:
                reject(f"检测样 {code} 的结果是「{text_of(entry, '检测结果')}」，只有不合格才需要复检")
            if text_of(entry, "复检样品"):
                reject(f"检测样 {code} 已经发起过复检样品 {entry['复检样品']}")
            retest = store.append("sample", {
                "status": "待送检",
                "pending": True,
                "abnormal": True,
                "version": 1,
                "样品编号": f"{code}-复",
                "批次编号": batch_code,
                "检测项目": text_of(entry, "检测项目"),
                "取样部位": text_of(entry, "取样部位"),
                "送检人": text_of(entry, "送检人"),
                "检测结果": "",
                "备注": f"由 {code} 发起复检",
                "复检样品": "",
            })
            entry["复检样品"] = retest["样品编号"]

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("复检样品", "")

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is not None:
            result.append({
                "module": "batch",
                "label": f"育苗批次 {batch['批次编号']}",
                "id": batch["id"],
                "status": batch["status"],
                "summary": f"检测未通过：{'是' if batch.get('检测未通过') else '否'}",
            })
        if text_of(entry, "复检样品"):
            retest = store.find_by("sample", "样品编号", text_of(entry, "复检样品"))
            if retest is not None:
                result.append({
                    "module": "sample",
                    "label": f"复检样品 {retest['样品编号']}",
                    "id": retest["id"],
                    "status": retest["status"],
                    "summary": retest.get("检测结果", "") or "待出结果",
                })
        return result
