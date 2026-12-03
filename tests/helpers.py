"""Test helpers. Build register and history rows in memory."""
from datetime import date

from caltrack.core import evaluate

TODAY = date(2026, 3, 1)


def reg(**kw):
    """A clean in_service row: last cal 2025-10-01, 12 months, due 2026-10-01."""
    row = {"asset_id": "T-1", "description": "Test gauge", "location": "Lab",
           "owner": "QA Lab Lead", "interval_months": "12", "grace_days": "0",
           "last_cal_date": "2025-10-01", "last_result": "pass",
           "certificate_ref": "CERT-T-1", "impact_ref": "", "status": "in_service",
           "next_due_date": ""}
    row.update(kw)
    return row


def hist(asset_id="T-1", cal_date="2025-10-01", result="pass", cert="CERT-T-1"):
    return {"asset_id": asset_id, "cal_date": cal_date, "result": result,
            "certificate_ref": cert}


def run(rows, history=None, today=TODAY, window=30):
    return evaluate(rows, history, today, window)


def ids(result):
    return [f.id for f in result.findings]
