import unittest
from datetime import date

from caltrack.core import due_state
from caltrack.dates import add_months

TODAY = date(2026, 3, 1)


class DateTests(unittest.TestCase):
    def test_add_months_basic(self):
        self.assertEqual(add_months(date(2025, 3, 15), 12), date(2026, 3, 15))
        self.assertEqual(add_months(date(2025, 1, 10), 6), date(2025, 7, 10))

    def test_add_months_month_end(self):
        self.assertEqual(add_months(date(2025, 8, 31), 6), date(2026, 2, 28))

    def test_add_months_leap_day(self):
        self.assertEqual(add_months(date(2024, 2, 29), 12), date(2025, 2, 28))

    def test_add_months_year_wrap(self):
        self.assertEqual(add_months(date(2025, 11, 15), 3), date(2026, 2, 15))
        self.assertEqual(add_months(date(2026, 1, 31), -2), date(2025, 11, 30))


class StatusTests(unittest.TestCase):
    def state(self, due, grace=0, status="in_service", window=30):
        return due_state(status, due, grace, TODAY, window)

    def test_ok(self):
        self.assertEqual(self.state(date(2026, 6, 1)), "OK")

    def test_due_today_is_due_soon(self):
        self.assertEqual(self.state(TODAY), "DUE_SOON")

    def test_due_soon_edge_window(self):
        self.assertEqual(self.state(date(2026, 3, 31)), "DUE_SOON")
        self.assertEqual(self.state(date(2026, 4, 1)), "OK")

    def test_day_after_due_no_grace_overdue(self):
        self.assertEqual(self.state(date(2026, 2, 28)), "OVERDUE")

    def test_in_grace_last_day(self):
        # due 2026-02-19 plus 10 days: grace ends today
        self.assertEqual(self.state(date(2026, 2, 19), grace=10), "IN_GRACE")

    def test_overdue_day_after_grace(self):
        self.assertEqual(self.state(date(2026, 2, 18), grace=10), "OVERDUE")

    def test_out_of_service_never_overdue(self):
        for status in ("out_of_service", "retired"):
            self.assertIsNone(self.state(date(2020, 1, 1), status=status))


if __name__ == "__main__":
    unittest.main()
