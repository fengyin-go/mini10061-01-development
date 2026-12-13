"""穴盘登记领域服务：摆放要落在使用中的苗床并受面积约束，清空和报废要看播种单进度。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService, as_float, as_int, reject, text_of
from app.store import store

# 每张穴盘连同操作通道占用 2 平米苗床面积。
AREA_PER_TRAY = 2


class TrayService(BaseModuleService):
    MODULE = "tray"
    ENTITY = "穴盘"
    LIST_FIELDS = ["穴盘编号", "规格孔数", "所在苗床", "批次编号", "负责人", "基质型号", "备注"]
    DETAIL_FIELDS = ["已播粒数"]
    REQUIRED_FIELDS = ["穴盘编号", "规格孔数", "批次编号", "负责人"]
    NUMERIC_FIELDS = ["规格孔数"]
    STATUS_ORDER = ["待摆放", "已摆放", "已清空", "已报废"]
    ACTION_RULES = {"摆放穴盘": "已摆放", "清空穴盘": "已清空", "报废穴盘": "已报废"}
    TRANSITIONS = {
        "摆放穴盘": ["待摆放"],
        "清空穴盘": ["已摆放"],
        "报废穴盘": ["待摆放", "已摆放"],
    }
    NEGATIVE_ACTIONS = ["报废穴盘"]
    CLOSED_STATUSES = ["已清空", "已报废"]
    LINKS = [
        {"label": "所在苗床", "module": "bed", "field": "苗床编号"},
        {"label": "所属育苗批次", "module": "batch", "field": "批次编号"},
    ]

    def apply(self, entry, action, operator, values, snapshot) -> None:
        code = text_of(entry, "穴盘编号")
        if action == "摆放穴盘" and str(values.get("所在苗床") or "").strip():
            entry["所在苗床"] = str(values["所在苗床"]).strip()
        bed_code = text_of(entry, "所在苗床")
        if action == "摆放穴盘":
            if not bed_code:
                reject(f"穴盘 {code} 没有填写所在苗床，不能摆放")
            bed = store.find_by("bed", "苗床编号", bed_code)
            if bed is None:
                reject(f"苗床 {bed_code} 不存在，无法摆放穴盘 {code}")
            if bed["status"] != "使用中":
                reject(f"苗床 {bed_code} 当前是「{bed['status']}」，只有使用中才能摆放穴盘")
            batch = store.find_by("batch", "批次编号", text_of(entry, "批次编号"))
            if batch is None:
                reject(f"批次 {text_of(entry, '批次编号')} 不存在，无法摆放穴盘 {code}")
            if batch["status"] == "已出圃":
                reject(f"批次 {batch['批次编号']} 已出圃，不能再摆放穴盘")
            placed = sum(1 for row in store.where("tray", 所在苗床=bed_code)
                         if row["status"] == "已摆放")
            if (placed + 1) * AREA_PER_TRAY > as_float(bed.get("面积平米")):
                reject(
                    f"苗床 {bed_code} 面积 {bed.get('面积平米')} 平米最多摆 "
                    f"{int(as_float(bed.get('面积平米')) // AREA_PER_TRAY)} 张穴盘，已摆 {placed} 张"
                )
            bed["占用穴盘数"] = placed + 1
        elif action == "清空穴盘":
            running = [row for row in store.where("sowing", 穴盘编号=code)
                       if row["status"] == "执行中"]
            if running:
                reject(f"穴盘 {code} 上还有执行中的播种单 {running[0]['播种单号']}，不能清空")
            self.release_bed(bed_code)
        elif action == "报废穴盘":
            active = [row for row in store.where("sowing", 穴盘编号=code)
                      if row["status"] in ("待执行", "执行中")]
            if active:
                reject(
                    f"穴盘 {code} 还有 {len(active)} 张未结束的播种单"
                    f"（{'、'.join(row['播种单号'] for row in active[:3])}），不能报废"
                )
            if entry["status"] == "已摆放":
                self.release_bed(bed_code)

    def release_bed(self, bed_code: str) -> None:
        """当前穴盘还没改状态，所以先按「仍然在架」统计再减掉这一张。"""
        bed = store.find_by("bed", "苗床编号", bed_code)
        if bed is None:
            return
        placed = sum(
            1 for row in store.where("tray", 所在苗床=bed_code) if row["status"] == "已摆放"
        )
        bed["占用穴盘数"] = max(0, placed - 1)

    def after_create(self, entry, snapshot) -> None:
        entry.setdefault("已播粒数", 0)

    def related(self, entry) -> list[dict[str, Any]]:
        code = text_of(entry, "穴盘编号")
        rows = store.where("sowing", 穴盘编号=code)
        return [
            {
                "module": "sowing",
                "label": f"播种单 {row['播种单号']}",
                "id": row["id"],
                "status": row["status"],
                "summary": f"计划 {row['播种粒数']} 粒，实际 {row['实际粒数']} 粒",
            }
            for row in rows
        ]
