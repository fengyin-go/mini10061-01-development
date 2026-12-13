"""移栽任务领域服务：完成移栽会扣减批次可移栽数量、清空来源穴盘并占用目标苗床。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, as_int, reject, text_of
from app.store import store

# 每 200 株移栽苗折算成目标苗床上的一张穴盘占用。
SEEDLINGS_PER_TRAY = 200
OPEN_DISEASE = ("待诊断", "已确诊", "处置中")


class TransplantService(BaseModuleService):
    MODULE = "transplant"
    ENTITY = "移栽单"
    LIST_FIELDS = ["移栽单号", "批次编号", "目标苗床", "移栽数量", "操作人", "计划日期", "备注"]
    DETAIL_FIELDS = ["实际移栽数量", "已清空穴盘"]
    REQUIRED_FIELDS = ["移栽单号", "批次编号", "目标苗床", "移栽数量", "操作人", "计划日期"]
    NUMERIC_FIELDS = ["移栽数量"]
    STATUS_ORDER = ["待移栽", "移栽中", "已完成", "已取消"]
    ACTION_RULES = {"开始移栽": "移栽中", "完成移栽": "已完成", "取消移栽": "已取消"}
    TRANSITIONS = {
        "开始移栽": ["待移栽"],
        "完成移栽": ["移栽中"],
        "取消移栽": ["待移栽", "移栽中"],
    }
    CLOSED_STATUSES = ["已完成", "已取消"]
    LINKS = [
        {"label": "移栽批次", "module": "batch", "field": "批次编号"},
        {"label": "目标苗床", "module": "bed", "field": "目标苗床"},
    ]

    def available(self, batch: dict[str, Any]) -> int:
        return max(0, as_int(batch.get("实际数量")) - as_int(batch.get("已移栽数量")))

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "移栽单号")
        batch_code = text_of(entry, "批次编号")
        bed_code = text_of(entry, "目标苗床")
        batch = store.find_by("batch", "批次编号", batch_code)
        bed = store.find_by("bed", "苗床编号", bed_code)
        if batch is None:
            reject(f"批次 {batch_code} 不存在，移栽单 {code} 无法执行")
        if bed is None:
            reject(f"目标苗床 {bed_code} 不存在，移栽单 {code} 无法执行")
        if action == "开始移栽":
            if batch["status"] != "可移栽":
                reject(f"批次 {batch_code} 当前是「{batch['status']}」，只有可移栽才能开始移栽")
            open_cases = [row for row in store.where("disease", 批次编号=batch_code)
                          if row["status"] in OPEN_DISEASE]
            if open_cases:
                reject(
                    f"批次 {batch_code} 还有 {len(open_cases)} 张未结案病害单，不能开始移栽"
                )
            if bed["status"] != "使用中":
                reject(f"目标苗床 {bed_code} 当前是「{bed['status']}」，只有使用中才能接收移栽")
            busy = [row for row in store.where("transplant", 目标苗床=bed_code)
                    if row["status"] == "移栽中" and row["id"] != entry["id"]]
            if busy:
                reject(f"目标苗床 {bed_code} 上已有移栽中的移栽单 {busy[0]['移栽单号']}")
            if as_int(entry.get("移栽数量")) <= 0:
                reject(f"移栽单 {code} 的移栽数量必须大于 0")
            if as_int(entry.get("移栽数量")) > self.available(batch):
                reject(
                    f"移栽单 {code} 要移栽 {entry['移栽数量']} 株，"
                    f"批次 {batch_code} 只剩 {self.available(batch)} 株可移栽"
                )
        elif action == "完成移栽":
            actual = as_int(values.get("实际移栽数量") or entry.get("实际移栽数量")
                            or entry.get("移栽数量"))
            if actual <= 0:
                reject(f"移栽单 {code} 必须回填大于 0 的实际移栽数量")
            if actual > self.available(batch):
                reject(
                    f"移栽单 {code} 实际移栽 {actual} 株，"
                    f"批次 {batch_code} 只剩 {self.available(batch)} 株可移栽"
                )
            entry["实际移栽数量"] = actual
            batch["已移栽数量"] = as_int(batch.get("已移栽数量")) + actual
            cleared: list[str] = []
            for tray in store.where("tray", 批次编号=batch_code):
                if tray["status"] != "已摆放":
                    continue
                tray["status"] = "已清空"
                tray["pending"] = False
                tray["version"] = as_int(tray.get("version"), 1) + 1
                cleared.append(text_of(tray, "穴盘编号"))
                source_bed = store.find_by("bed", "苗床编号", text_of(tray, "所在苗床"))
                if source_bed is not None:
                    source_bed["占用穴盘数"] = max(0, as_int(source_bed.get("占用穴盘数")) - 1)
            entry["已清空穴盘"] = "、".join(cleared)
            bed["占用穴盘数"] = as_int(bed.get("占用穴盘数")) + max(
                1, -(-actual // SEEDLINGS_PER_TRAY))
        elif action == "取消移栽":
            if as_int(entry.get("实际移栽数量")) > 0:
                reject(f"移栽单 {code} 已经移走 {entry['实际移栽数量']} 株，不能再取消")

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("实际移栽数量", 0)
        entry.setdefault("已清空穴盘", "")

    def related(self, entry) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
        if batch is not None:
            result.append({
                "module": "batch",
                "label": f"育苗批次 {batch['批次编号']}",
                "id": batch["id"],
                "status": batch["status"],
                "summary": f"可移栽 {self.available(batch)} 株",
            })
        bed = store.find_by("bed", "苗床编号", text_of(entry, "目标苗床"))
        if bed is not None:
            result.append({
                "module": "bed",
                "label": f"苗床 {bed['苗床编号']}",
                "id": bed["id"],
                "status": bed["status"],
                "summary": f"占用穴盘 {bed['占用穴盘数']} 张",
            })
        return result
