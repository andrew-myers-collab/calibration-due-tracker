import contextlib
import io
import json
import os
import tempfile
import unittest

from caltrack import sample
from caltrack.cli import main
from caltrack.core import evaluate, read_csv, REGISTER_REQUIRED, HISTORY_COLS
from caltrack.dates import parse_date


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        sample.generate(cls.tmp.name)
        cls.reg = os.path.join(cls.tmp.name, "register.csv")
        cls.hist = os.path.join(cls.tmp.name, "history.csv")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_exit_codes_check(self):
        code, out, _ = cli("check", "--register", self.reg, "--today", "2026-03-01")
        self.assertEqual(code, 1)
        self.assertIn("CAL010", out)
        # far in the past: no OVERDUE and no bad dates in the future, but the bad date row stays
        clean = os.path.join(self.tmp.name, "clean.csv")
        with open(self.reg, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        with open(clean, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines[:3]) + "\n")  # header plus assets 001 and 002
        code, _, _ = cli("check", "--register", clean, "--today", "2026-02-01")
        self.assertEqual(code, 0)

    def test_exit_codes_due(self):
        code, out, _ = cli("due", "--register", self.reg, "--today", "2026-03-01")
        self.assertEqual(code, 1)
        self.assertIn("OVERDUE", out)
        code, _, _ = cli("due", "--register", self.reg, "--today", "2025-01-01")
        self.assertEqual(code, 0)
        code, _, _ = cli("--today", "2025-01-01", "schedule", "--register", self.reg,
                         "--month", "2026-03")
        self.assertEqual(code, 0)

    def test_exit_2_missing_column(self):
        bad = os.path.join(self.tmp.name, "bad.csv")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("asset_id,description\nX,Y\n")
        code, _, err = cli("check", "--register", bad, "--today", "2026-03-01")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error: "))
        self.assertIn("missing column", err)
        code, _, err = cli("check", "--register", os.path.join(self.tmp.name, "none.csv"))
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error: "))

    def test_exit_2_bad_today(self):
        code, _, err = cli("due", "--register", self.reg, "--today", "2026-13-40")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error: "))
        code, _, err = cli("due", "--register", self.reg, "--window", "abc")
        self.assertEqual(code, 2)
        code, _, err = cli("schedule", "--register", self.reg)
        self.assertEqual(code, 2)

    def test_planted_match(self):
        with open(os.path.join(self.tmp.name, "planted.json"), encoding="utf-8") as fh:
            planted = json.load(fh)
        result = evaluate(read_csv(self.reg, REGISTER_REQUIRED),
                          read_csv(self.hist, HISTORY_COLS), parse_date("2026-03-01"), 30)
        actual = {}
        for f in result.findings:
            actual.setdefault(f.asset_id, set()).add(f.id)
        self.assertEqual({k: sorted(v) for k, v in actual.items()}, planted)
        self.assertEqual(result.rows, 24)

    def test_demo_exit_1_and_shape(self):
        code, out, _ = cli("demo")
        self.assertEqual(code, 1)
        self.assertIn("Checked 24 assets: 10 ERROR, 8 WARN", out)
        self.assertIn("Calibration due (window 30 days, today 2026-03-01)", out)
        self.assertIn("  OVERDUE   DEMO-CAL-004  due 2025-12-01  -90 days  grace 0   QA Lab Lead", out)
        self.assertIn("  IN_GRACE  DEMO-CAL-009  due 2026-02-25   -4 days  grace 10  Production Lead", out)
        self.assertIn("  DUE_SOON  DEMO-CAL-012  due 2026-03-01    0 days  grace 0   QA Lab Lead", out)

    def test_global_options_after_command(self):
        code, out, _ = cli("due", "--register", self.reg, "--today", "2026-03-01",
                           "--format", "json")
        self.assertEqual(json.loads(out)["today"], "2026-03-01")

    def test_schedule_month_cli(self):
        code, out, _ = cli("schedule", "--register", self.reg, "--history", self.hist,
                           "--month", "2026-03", "--today", "2026-03-01")
        self.assertEqual(code, 0)
        self.assertIn("DEMO-CAL-012", out)
        self.assertNotIn("DEMO-CAL-020", out)  # retired


if __name__ == "__main__":
    unittest.main()
