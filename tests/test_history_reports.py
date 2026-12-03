import json
import unittest
from datetime import date

from caltrack import report
from tests.helpers import TODAY, hist, reg, run


class HistoryTests(unittest.TestCase):
    def test_latest_history_row_wins(self):
        rows = [hist(cal_date="2025-10-01"), hist(cal_date="2026-01-15"),
                hist(cal_date="2024-10-01")]
        asset = run([reg(last_cal_date="2026-01-15")], rows).assets[0]
        self.assertEqual(asset.last_cal_date, date(2026, 1, 15))

    def test_history_replaces_register_fields(self):
        rows = [hist(cal_date="2026-01-15", result="pass_adjusted", cert="CERT-NEW")]
        asset = run([reg()], rows).assets[0]
        self.assertEqual(asset.last_cal_date, date(2026, 1, 15))
        self.assertEqual(asset.last_result, "pass_adjusted")
        self.assertEqual(asset.certificate_ref, "CERT-NEW")
        self.assertEqual(asset.due, date(2027, 1, 15))


def _sample_assets():
    rows = [
        reg(asset_id="A-OK"),
        reg(asset_id="A-SOON2", last_cal_date="2025-03-20"),  # due 2026-03-20
        reg(asset_id="A-SOON1", last_cal_date="2025-03-10"),  # due 2026-03-10
        reg(asset_id="A-GRACE", last_cal_date="2025-02-20", grace_days="30"),
        reg(asset_id="A-OD2", last_cal_date="2025-02-10"),  # due 2026-02-10
        reg(asset_id="A-OD1", last_cal_date="2024-12-01"),  # due 2025-12-01
        reg(asset_id="A-OOS", last_cal_date="2025-03-05", status="out_of_service"),
        reg(asset_id="A-RET", last_cal_date="2025-03-06", status="retired"),
    ]
    return run(rows).assets


class ReportTests(unittest.TestCase):
    def test_due_sort_order(self):
        items = report.due_items(_sample_assets())
        self.assertEqual([a.asset_id for a in items],
                         ["A-OD1", "A-OD2", "A-GRACE", "A-SOON1", "A-SOON2"])

    def test_schedule_month(self):
        items = report.schedule_items(_sample_assets(), date(2026, 3, 1), date(2026, 3, 31))
        # out_of_service is included, retired is not, sorted by due date
        self.assertEqual([a.asset_id for a in items], ["A-OOS", "A-SOON1", "A-SOON2"])
        text = report.schedule_report(_sample_assets(), date(2026, 3, 1), date(2026, 3, 31), "text")
        self.assertIn("OUT_OF_SERVICE", text)

    def test_schedule_range_inclusive(self):
        items = report.schedule_items(_sample_assets(), date(2026, 3, 10), date(2026, 3, 20))
        self.assertEqual([a.asset_id for a in items], ["A-SOON1", "A-SOON2"])
        items = report.schedule_items(_sample_assets(), date(2026, 3, 11), date(2026, 3, 19))
        self.assertEqual(items, [])

    def test_format_json_shape(self):
        data = json.loads(report.due_report(_sample_assets(), TODAY, 30, "json"))
        self.assertEqual(set(data), {"today", "window_days", "counts", "items"})
        self.assertEqual(data["items"][0]["asset_id"], "A-OD1")
        self.assertEqual(data["items"][0]["days_to_due"], -90)
        self.assertEqual(data["counts"]["retired"], 1)
        result = run([reg(owner="")])
        data = json.loads(report.check_report(result, TODAY, "json"))
        self.assertEqual(data["errors"], 1)
        self.assertEqual(set(data["findings"][0]),
                         {"file", "row", "id", "severity", "asset_id", "message"})

    def test_format_md_has_table(self):
        text = report.due_report(_sample_assets(), TODAY, 30, "md")
        self.assertIn("| Status | Asset |", text)
        self.assertIn("|---|", text)
        text = report.check_report(run([reg(owner="")]), TODAY, "md")
        self.assertIn("| CAL001 |", text)

    def test_text_line_shape(self):
        text = report.due_report(_sample_assets(), TODAY, 30, "text")
        self.assertEqual(text.splitlines()[0],
                         "Calibration due (window 30 days, today 2026-03-01)")
        self.assertIn("  OVERDUE   A-OD1  due 2025-12-01  -90 days  grace 0   QA Lab Lead", text)

    def test_finding_line_format(self):
        line = run([reg(owner="")]).findings[0].line()
        self.assertTrue(line.startswith("register.csv:1: CAL001 ERROR T-1: "))


if __name__ == "__main__":
    unittest.main()
