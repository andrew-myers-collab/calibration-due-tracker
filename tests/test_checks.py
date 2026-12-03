import unittest

from tests.helpers import hist, ids, reg, run


class CheckTests(unittest.TestCase):
    def test_clean_row_has_no_findings(self):
        self.assertEqual(ids(run([reg()])), [])

    def test_cal001(self):
        self.assertEqual(ids(run([reg(owner="")])), ["CAL001"])
        self.assertNotIn("CAL001", ids(run([reg()])))

    def test_cal002_interval(self):
        for bad in ("0", "61", "abc", "12.5"):
            self.assertEqual(ids(run([reg(interval_months=bad)])), ["CAL002"], bad)
        self.assertEqual(ids(run([reg(grace_days="61")])), ["CAL002"])
        self.assertEqual(ids(run([reg(grace_days="")])), [])  # blank grace is 0
        self.assertEqual(ids(run([reg(status="broken")])), ["CAL002"])

    def test_cal002_date(self):
        self.assertEqual(ids(run([reg(last_cal_date="2025-13-01")])), ["CAL002"])
        self.assertEqual(ids(run([reg(last_cal_date="2025/10/01")])), ["CAL002"])
        self.assertEqual(ids(run([reg(next_due_date="2026-02-30")])), ["CAL002"])

    def test_cal002_skips_later_checks(self):
        # a bad date row would also be a missing certificate, but CAL021 is skipped
        self.assertEqual(ids(run([reg(last_cal_date="bad", certificate_ref="")])), ["CAL002"])

    def test_cal003(self):
        result = run([reg(), reg()])
        self.assertEqual(ids(result), ["CAL003"])
        self.assertEqual(result.findings[0].row, 2)
        self.assertEqual(len(result.assets), 1)
        self.assertEqual(ids(run([reg(), reg(asset_id="T-2")])), [])

    def test_cal004(self):
        self.assertEqual(ids(run([reg(last_cal_date="2026-03-02")])), ["CAL004"])
        self.assertEqual(ids(run([reg(last_cal_date="2026-03-01")])), [])

    def test_cal010(self):
        row = reg(last_cal_date="2025-02-01")  # due 2026-02-01
        self.assertEqual(ids(run([row])), ["CAL010"])
        self.assertEqual(run([row]).findings[0].severity, "ERROR")
        self.assertEqual(ids(run([reg()])), [])

    def test_cal011(self):
        row = reg(last_cal_date="2025-02-20", grace_days="30")  # due 02-20, grace to 03-22
        result = run([row])
        self.assertEqual(ids(result), ["CAL011"])
        self.assertEqual(result.findings[0].severity, "WARN")
        self.assertEqual(ids(run([reg()])), [])

    def test_cal012(self):
        row = reg(last_cal_date="2025-03-10")  # due 2026-03-10
        result = run([row])
        self.assertEqual(ids(result), ["CAL012"])
        self.assertEqual(result.findings[0].severity, "WARN")
        self.assertEqual(ids(run([row], window=5)), [])

    def test_cal013(self):
        self.assertEqual(ids(run([reg(next_due_date="2026-11-01")])), ["CAL013"])
        self.assertEqual(ids(run([reg(next_due_date="2026-10-01")])), [])
        self.assertEqual(ids(run([reg(next_due_date="")])), [])

    def test_cal020_flag(self):
        self.assertEqual(ids(run([reg(last_result="fail")])), ["CAL020"])

    def test_cal020_with_impact_ref_clean(self):
        self.assertEqual(ids(run([reg(last_result="fail", impact_ref="IMPACT-T-1")])), [])
        # out of service with a failed result is not flagged
        self.assertEqual(ids(run([reg(last_result="fail", status="out_of_service")])), [])

    def test_cal021(self):
        result = run([reg(certificate_ref="")])
        self.assertEqual(ids(result), ["CAL021"])
        self.assertEqual(result.findings[0].severity, "WARN")
        self.assertEqual(ids(run([reg()])), [])

    def test_cal030(self):
        recent = reg(status="retired", last_cal_date="2025-12-01")
        old = reg(status="retired", last_cal_date="2025-02-28")
        self.assertEqual(ids(run([recent])), ["CAL030"])
        self.assertEqual(ids(run([old])), [])

    def test_cal040(self):
        self.assertEqual(ids(run([reg()], [hist("OTHER")])), ["CAL040", "CAL042"])
        self.assertEqual(ids(run([reg()], [hist()])), [])
        self.assertEqual(ids(run([reg()], None)), [])  # no history given: no CAL040

    def test_cal041(self):
        result = run([reg()], [hist(cal_date="2025-11-01")])
        self.assertEqual(ids(result), ["CAL041"])
        self.assertEqual(result.findings[0].severity, "WARN")
        self.assertEqual(ids(run([reg()], [hist()])), [])

    def test_cal042(self):
        result = run([reg()], [hist(), hist("GHOST"), hist("GHOST", "2024-01-01")])
        self.assertEqual(ids(result), ["CAL042"])
        self.assertEqual(result.findings[0].asset_id, "GHOST")
        self.assertEqual(result.findings[0].file, "history.csv")


if __name__ == "__main__":
    unittest.main()
