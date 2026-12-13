"""跨模块业务链路测试：每条用例都从一次用户操作追到下游单据的实际变化。

测试用独立的临时数据库，每个用例开始前重新灌一次示例数据，
这样断言看到的一定是本次操作产生的结果，而不是上一条用例的残留。
"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

TMP_DIR = tempfile.mkdtemp(prefix="seedling-tests-")
os.environ["WORKBENCH_DB"] = str(Path(TMP_DIR) / "workbench.sqlite3")

from app.routers.resource import create_entry, related_entries, run_action  # noqa: E402
from app.schemas import ActionPayload, EntryPayload  # noqa: E402
from app.services import service_for  # noqa: E402
from app.store import ConflictError, store  # noqa: E402


class FlowTestCase(unittest.TestCase):
    DB_PATH = Path(TMP_DIR) / "workbench.sqlite3"

    def setUp(self) -> None:
        # 每次都删库重灌，保证断言只看到本条用例产生的变化。
        if self.DB_PATH.exists():
            self.DB_PATH.unlink()
        store.__init__(str(self.DB_PATH))

    def act(self, module: str, entry_id: int, action: str, **kwargs):
        payload = ActionPayload(action=action, **kwargs)
        return run_action(module, entry_id, payload)

    def ok(self, module: str, entry_id: int, action: str, **kwargs):
        result = self.act(module, entry_id, action, **kwargs)
        self.assertTrue(result.ok, f"{module}/{entry_id}/{action} 应成功：{result.message}")
        return result

    def refused(self, module: str, entry_id: int, action: str, **kwargs):
        try:
            result = self.act(module, entry_id, action, **kwargs)
        except ConflictError as exc:
            return str(exc)
        self.assertFalse(result.ok, f"{module}/{entry_id}/{action} 应被拒绝")
        return result.message

    def service(self, module: str):
        return service_for(module)


class PlanAndBatchFlow(FlowTestCase):
    def test_plan_release_creates_batches(self):
        plan = self.service("plan").get_entry(4)
        self.assertEqual(plan["status"], "草稿")
        self.ok("plan", 4, "下达计划", operator="林岚")
        batches = self.service("batch").list_entries(page=1, size=50)[0]
        created = [row for row in batches if row["来源计划"] == "PLAN-2026-04"]
        self.assertEqual(len(created), 2)
        self.assertEqual(created[0]["目标数量"], 1600)
        self.assertEqual(self.service("plan").get_entry(4)["已排产批次"], 2)

    def test_plan_release_twice_is_refused(self):
        message = self.refused("plan", 1, "下达计划", operator="林岚")
        self.assertIn("草稿", message)

    def test_plan_cannot_close_while_batch_unshipped(self):
        self.ok("plan", 2, "标记执行", operator="周启明")
        message = self.refused("plan", 2, "完结计划", operator="周启明")
        self.assertIn("未出圃", message)

    def test_batch_cannot_register_sowing_without_done_order(self):
        message = self.refused("batch", 1, "登记播种", operator="林岚")
        self.assertIn("还没有已完成的播种单", message)


class TraySowingBatchFlow(FlowTestCase):
    def test_tray_place_sowing_and_batch_register(self):
        self.ok("tray", 1, "摆放穴盘", operator="林岚", values={"所在苗床": "BED-A-01"})
        self.assertEqual(self.service("bed").get_entry(1)["占用穴盘数"], 2)
        self.ok("sowing", 1, "开始播种", operator="林岚")
        self.ok("sowing", 1, "完成播种", operator="林岚", values={"实际粒数": 70})
        self.assertEqual(self.service("tray").get_entry(2)["已播粒数"], 70)
        self.ok("batch", 1, "登记播种", operator="林岚")
        batch = self.service("batch").get_entry(1)
        self.assertEqual(batch["status"], "出苗期")
        self.assertEqual(batch["实际数量"], 70)

    def test_sowing_rejects_more_than_tray_capacity(self):
        self.ok("sowing", 1, "开始播种", operator="林岚")
        message = self.refused("sowing", 1, "完成播种", operator="林岚", values={"实际粒数": 500})
        self.assertIn("超过穴盘", message)

    def test_sowing_rejects_tray_bound_to_other_batch(self):
        order = self.service("sowing").create_entry(
            {"播种单号": "SOWI-0009", "批次编号": "BATC-2026-02", "穴盘编号": "TRAY-0002",
             "播种粒数": 40, "操作人": "周启明", "作业时间": "2026-12-13"},
            operator="周启明",
        )[0]
        message = self.refused("sowing", order["id"], "开始播种", operator="周启明")
        self.assertIn("不一致", message)

    def test_bed_cannot_fallow_with_tray_on_it(self):
        message = self.refused("bed", 1, "转入休耕", operator="林岚")
        self.assertIn("已摆放穴盘", message)

    def test_tray_clear_blocked_by_running_sowing(self):
        self.ok("sowing", 1, "开始播种", operator="林岚")
        message = self.refused("tray", 2, "清空穴盘", operator="林岚")
        self.assertIn("执行中的播种单", message)


class ClimateAlarmPatrolFlow(FlowTestCase):
    def test_over_limit_reading_creates_alarm(self):
        reading = self.service("climate").create_entry(
            {"读数编号": "CLIM-0009", "苗床编号": "BED-A-02", "温度数值": "35.2",
             "湿度数值": "50", "采集时间": "2026-12-13T14:00", "采集设备": "传感器B1"},
            operator="林岚",
        )[0]
        self.ok("climate", reading["id"], "标记超限", operator="林岚")
        alarms = self.service("alarm").list_entries(page=1, size=50)[0]
        created = [row for row in alarms if row["读数编号"] == "CLIM-0009"]
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["告警类型"], "高温")
        self.assertEqual(created[0]["处理人"], "林岚")

    def test_normal_reading_cannot_be_marked_over_limit(self):
        message = self.refused("climate", 1, "标记超限", operator="林岚")
        self.assertIn("都没有超出阈值", message)

    def test_alarm_cannot_clear_before_reading_decided(self):
        self.ok("alarm", 1, "接手处理", operator="周启明")
        message = self.refused("alarm", 1, "解除告警", operator="周启明")
        self.assertIn("没有结论前不能解除", message)

    def test_alarm_escalation_creates_patrol(self):
        self.ok("alarm", 1, "升级告警", operator="周启明")
        alarm = self.service("alarm").get_entry(1)
        self.assertTrue(alarm["升级巡检单"])
        patrol = store.find_by("patrol", "巡检单号", alarm["升级巡检单"])
        self.assertIsNotNone(patrol)
        self.assertEqual(patrol["苗床编号"], "BED-A-02")
        self.assertEqual(patrol["来源告警"], "ALAR-0001")

    def test_reading_cannot_be_dropped_with_open_alarm(self):
        reading = self.service("climate").create_entry(
            {"读数编号": "CLIM-0010", "苗床编号": "BED-A-02", "温度数值": "36.5",
             "湿度数值": "45", "采集时间": "2026-12-13T15:00", "采集设备": "传感器B1"},
            operator="周启明",
        )[0]
        self.ok("climate", reading["id"], "标记超限", operator="周启明")
        message = self.refused("climate", reading["id"], "丢弃读数", operator="周启明",
                               values={"丢弃原因": "传感器异常"})
        self.assertIn("未解除的告警单", message)


class PatrolDiseaseFlow(FlowTestCase):
    def test_patrol_with_disease_creates_cases_for_batches_on_bed(self):
        self.ok("patrol", 1, "提交巡检", operator="林岚",
                values={"问题类别": "病害", "发现问题": "茎基腐烂"})
        patrol = self.service("patrol").get_entry(1)
        self.assertTrue(patrol["已上报病害单"])
        created = store.where("disease", 来源巡检单="PATR-0001")
        self.assertIn("BATC-2026-01", {row["批次编号"] for row in created})
        batch = self.service("batch").get_entry(1)
        self.assertTrue(batch["病害隔离"])

    def test_patrol_with_disease_on_empty_bed_is_refused(self):
        order = self.service("patrol").create_entry(
            {"巡检单号": "PATR-0009", "苗床编号": "BED-B-01", "巡检人": "周启明",
             "巡检时间": "2026-12-13"},
            operator="周启明",
        )[0]
        message = self.refused("patrol", order["id"], "提交巡检", operator="周启明",
                               values={"问题类别": "病害", "发现问题": "叶片发黄"})
        self.assertIn("没有绑定任何育苗批次", message)

    def test_patrol_review_rejects_same_person(self):
        self.ok("patrol", 1, "提交巡检", operator="林岚")
        message = self.refused("patrol", 1, "提交复核", operator="林岚")
        self.assertIn("不能和巡检人", message)

    def test_open_disease_blocks_transplant(self):
        message = self.refused("transplant", 1, "开始移栽", operator="林岚")
        self.assertIn("未结案病害单", message)

    def test_disease_close_requires_distinct_reviewer(self):
        self.ok("disease", 1, "提交诊断", operator="周启明", values={"发病面积": 40})
        self.ok("disease", 1, "开始处置", operator="周启明", values={"处置方案": "拔除病株"})
        message = self.refused("disease", 1, "结案病害", operator="周启明")
        self.assertIn("不能和上报人", message)


class HardenGradeShipTraceFlow(FlowTestCase):
    def test_ship_requires_hardening_grade_and_clean_health(self):
        message = self.refused("ship", 2, "发起交接", operator="林岚")
        self.assertIn("还没有结束炼苗", message)

    def test_full_handover_to_trace(self):
        self.ok("disease", 2, "结案病害", operator="周启明")
        self.ok("harden", 1, "结束炼苗", operator="林岚", values={"通风强度": "强"})
        self.assertTrue(self.service("batch").get_entry(3)["已炼苗"])
        self.ok("grade", 1, "提交分级", operator="林岚")
        self.ok("grade", 1, "提交复核", operator="周启明")
        self.ok("ship", 2, "发起交接", operator="林岚")
        self.assertEqual(self.service("ship").get_entry(2)["箱数"], 5)
        self.ok("ship", 2, "确认签收", operator="陈禾")
        trace = self.service("trace").list_entries(page=1, size=20)[0]
        codes = [row for row in trace if row["出圃单号"] == "SHIP-0002"]
        self.assertEqual(len(codes), 1)
        self.assertEqual(codes[0]["追溯码"], "SH-SHIP-0002")
        self.assertEqual(self.service("batch").get_entry(3)["status"], "已出圃")

    def test_ship_sign_requires_receiver(self):
        self.ok("disease", 2, "结案病害", operator="周启明")
        self.ok("harden", 1, "结束炼苗", operator="林岚", values={"通风强度": "强"})
        self.ok("grade", 1, "提交分级", operator="林岚")
        self.ok("grade", 1, "提交复核", operator="周启明")
        self.ok("ship", 2, "发起交接", operator="林岚")
        message = self.refused("ship", 2, "确认签收", operator="林岚")
        self.assertIn("不能代签", message)

    def test_ship_reject_rolls_back_batch_and_voids_trace(self):
        self.ok("disease", 2, "结案病害", operator="周启明")
        self.ok("harden", 1, "结束炼苗", operator="林岚", values={"通风强度": "强"})
        self.ok("grade", 1, "提交分级", operator="林岚")
        self.ok("grade", 1, "提交复核", operator="周启明")
        self.ok("ship", 2, "发起交接", operator="林岚")
        self.assertEqual(self.service("batch").get_entry(3)["已出圃数量"], 600)
        self.ok("ship", 2, "登记拒收", operator="陈禾", values={"拒收原因": "箱体受潮"})
        self.assertEqual(self.service("batch").get_entry(3)["已出圃数量"], 0)

    def test_grade_cannot_exceed_unshipped_quantity(self):
        message = self.refused("grade", 1, "提交分级", operator="林岚",
                               values={"合格数量": 9999})
        self.assertIn("超过批次", message)


class DutyHandoverFlow(FlowTestCase):
    def test_handover_lists_open_items(self):
        self.ok("duty", 1, "发起交接", operator="林岚")
        carried = self.service("duty").get_entry(1)["遗留事项"]
        self.assertIn("ALAR-0001", carried)
        self.assertIn("PATR-0001", carried)

    def test_confirm_transfers_ownership(self):
        self.ok("duty", 1, "发起交接", operator="林岚")
        self.ok("duty", 1, "确认接班", operator="周启明")
        self.assertEqual(self.service("alarm").get_entry(2)["处理人"], "周启明")
        self.assertEqual(self.service("patrol").get_entry(1)["巡检人"], "周启明")

    def test_confirm_requires_successor(self):
        self.ok("duty", 1, "发起交接", operator="林岚")
        message = self.refused("duty", 1, "确认接班", operator="林岚")
        self.assertIn("不能代确认", message)


class IdempotencyAndConflict(FlowTestCase):
    def test_same_request_key_applies_once(self):
        first = self.ok("alarm", 1, "接手处理", operator="周启明", request_key="REQ-1")
        second = self.ok("alarm", 1, "接手处理", operator="周启明", request_key="REQ-1")
        self.assertEqual(first.version, second.version)
        self.assertIn("重复请求", second.message)
        self.assertEqual(self.service("alarm").get_entry(1)["version"], 2)

    def test_stale_version_is_refused(self):
        self.ok("alarm", 1, "接手处理", operator="周启明")
        message = self.refused("alarm", 1, "解除告警", operator="周启明", expected_version=1)
        self.assertIn("已被他人更新", message)

    def test_receipt_records_the_action(self):
        self.ok("alarm", 1, "接手处理", operator="周启明", request_key="REQ-2")
        receipts = self.service("alarm").receipts(1)
        self.assertEqual(len(receipts), 1)
        self.assertEqual(receipts[0]["action"], "接手处理")

    def test_create_entry_is_idempotent_by_request_key(self):
        payload = {"批次编号": "BATC-2026-77", "作物名称": "番茄", "播种日期": "2026-12-01",
                   "负责人": "林岚", "目标数量": "300"}
        first = create_entry("batch", EntryPayload(values=payload, operator="林岚",
                                                   request_key="NEW-1"))
        second = create_entry("batch", EntryPayload(values=payload, operator="林岚",
                                                    request_key="NEW-1"))
        self.assertTrue(first.ok and second.ok)
        self.assertEqual(first.entry["id"], second.entry["id"])
        self.assertIn("重复请求", second.message)

    def test_create_entry_reports_missing_fields(self):
        result = create_entry("batch", EntryPayload(values={"作物名称": "番茄"}))
        self.assertFalse(result.ok)
        self.assertIn("缺少必填字段", result.message)

    def test_related_endpoint_returns_cross_module_rows(self):
        rows = related_entries("batch", 3)
        modules = {row["module"] for row in rows}
        self.assertIn("tray", modules)
        self.assertIn("ship", modules)


class SeedConsistency(FlowTestCase):
    def test_seed_cross_references_resolve(self):
        for module in store.module_names():
            for row in store.rows(module):
                self.assertGreaterEqual(int(row["version"]), 1, f"{module} 记录缺少版本号")
        batch_codes = {row["批次编号"] for row in store.rows("batch")}
        for row in store.rows("tray"):
            if row["批次编号"]:
                self.assertIn(row["批次编号"], batch_codes)
        bed_codes = {row["苗床编号"] for row in store.rows("bed")}
        for row in store.rows("tray"):
            if row["所在苗床"]:
                self.assertIn(row["所在苗床"], bed_codes)

    def test_overview_counts_every_module(self):
        overview = store.overview()
        self.assertEqual(overview["cards"][0]["value"], 20)
        self.assertEqual(len(overview["modules"]), 20)


if __name__ == "__main__":
    unittest.main()
