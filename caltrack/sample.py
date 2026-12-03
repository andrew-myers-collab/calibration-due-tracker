"""Write the fixed synthetic sample. All data is fake. No randomness.

The sample is built for today = 2026-03-01.
"""
import csv
import json
import os
from datetime import date

from .core import HISTORY_COLS, REGISTER_COLS
from .dates import add_months

SAMPLE_TODAY = "2026-03-01"
QA, PROD, MAINT = "QA Lab Lead", "Production Lead", "Maintenance Lead"


def _asset(n, desc, loc, owner, interval, grace, last, result="pass", cert="auto",
           impact="", status="in_service", next_due="auto", aid=None):
    aid = aid or f"DEMO-CAL-{n:03d}"
    if cert == "auto":
        cert = f"CERT-DEMO-{n:04d}"
    if next_due == "auto":
        next_due = str(add_months(date.fromisoformat(last), interval))
    return {"asset_id": aid, "description": desc, "location": loc, "owner": owner,
            "interval_months": str(interval), "grace_days": str(grace),
            "last_cal_date": last, "last_result": result, "certificate_ref": cert,
            "impact_ref": impact, "status": status, "next_due_date": next_due}


def register_rows():
    return [
        _asset(1, "Digital caliper 150 mm", "Lab A", QA, 12, 0, "2025-03-15"),
        _asset(2, "Micrometer 25 mm", "Lab A", QA, 12, 0, "2025-10-01"),
        _asset(3, "Pressure gauge 10 bar", "Line 2", PROD, 6, 0, "2025-08-27"),
        _asset(4, "Height gauge 300 mm", "Lab A", QA, 12, 0, "2024-12-01"),
        _asset(5, "Torque wrench 50 Nm", "Line 1", MAINT, 12, 10, "2025-02-10"),
        _asset(6, "Dial indicator 10 mm", "Lab B", QA, 6, 0, "2025-12-15"),
        _asset(7, "Thermometer probe", "Line 2", PROD, 12, 5, "2025-07-01"),
        _asset(8, "Bench scale 5 kg", "Line 1", PROD, 24, 0, "2025-01-10", next_due=""),
        _asset(9, "Pin gauge set", "Lab B", PROD, 12, 10, "2025-02-25"),
        _asset(10, "Gauge block set", "Lab A", QA, 6, 7, "2025-08-31"),
        _asset(11, "Hardness tester block", "Lab B", QA, 12, 0, "2025-11-20"),
        _asset(12, "Surface plate 400 mm", "Lab A", QA, 12, 0, "2025-03-01"),
        _asset(13, "Thread ring gauge", "Line 2", PROD, 6, 0, "2025-09-30"),
        _asset(14, "Force gauge 20 N", "Lab B", QA, 12, 0, "2026-01-20", result="fail"),
        _asset(15, "Optical comparator", "Lab A", QA, 12, 0, "2026-01-22", result="fail",
               impact="IMPACT-DEMO-0001"),
        _asset(16, "Depth gauge 200 mm", "Lab B", QA, 12, 0, "2025-13-01", next_due=""),
        _asset(17, "Digital multimeter", "Line 1", MAINT, 12, 0, "2026-04-10"),
        _asset(18, "Spare pressure gauge", "Store", MAINT, 12, 0, "2024-06-01",
               status="out_of_service"),
        _asset(19, "Spare caliper 300 mm", "Store", MAINT, 12, 0, "2024-09-01",
               status="out_of_service"),
        _asset(20, "Old height gauge", "Store", QA, 12, 0, "2025-12-01", status="retired"),
        _asset(21, "Humidity meter", "Lab B", QA, 12, 0, "2025-11-05", cert=""),
        _asset(22, "Torque screwdriver", "Line 1", MAINT, 12, 0, "2025-10-10",
               next_due="2026-11-10"),
        _asset(23, "Old micrometer 50 mm", "Store", QA, 12, 0, "2023-01-01", status="retired"),
        _asset(7, "Thermometer probe", "Line 2", PROD, 12, 5, "2025-07-01"),  # duplicate id
    ]


# Expected finding IDs per asset id. Assets not listed expect none.
PLANTED = {
    "DEMO-CAL-001": ["CAL012"], "DEMO-CAL-003": ["CAL010"], "DEMO-CAL-004": ["CAL010"],
    "DEMO-CAL-005": ["CAL010"], "DEMO-CAL-007": ["CAL003"], "DEMO-CAL-008": ["CAL041"],
    "DEMO-CAL-009": ["CAL011"], "DEMO-CAL-010": ["CAL011"], "DEMO-CAL-011": ["CAL040"],
    "DEMO-CAL-012": ["CAL012"], "DEMO-CAL-013": ["CAL012"], "DEMO-CAL-014": ["CAL020"],
    "DEMO-CAL-016": ["CAL002"], "DEMO-CAL-017": ["CAL004"], "DEMO-CAL-020": ["CAL030"],
    "DEMO-CAL-021": ["CAL021"], "DEMO-CAL-022": ["CAL013"], "DEMO-CAL-099": ["CAL042"],
}


def history_rows(register):
    """Build 2 to 3 history rows per asset. Skip DEMO-CAL-011. Add one orphan."""
    rows, done = [], set()
    for n, r in enumerate(register):
        aid = r["asset_id"]
        if aid in done or aid == "DEMO-CAL-011":
            continue
        done.add(aid)
        interval = int(r["interval_months"])
        cert = r["certificate_ref"]
        if aid == "DEMO-CAL-016":  # register date is bad; give valid history
            dates = ["2025-06-01", "2024-06-01"]
        elif aid == "DEMO-CAL-008":  # register date is older than the latest history row
            dates = ["2025-04-10", r["last_cal_date"], "2022-12-10"]
        else:
            last = date.fromisoformat(r["last_cal_date"])
            dates = [str(last), str(add_months(last, -interval))]
            if n % 2 == 0:
                dates.append(str(add_months(last, -2 * interval)))
        for k, d in enumerate(dates):
            result = r["last_result"] if k == 0 else "pass"
            ref = cert if k == 0 else f"{r['certificate_ref'] or 'CERT-DEMO-0000'}-P{k}"
            rows.append({"asset_id": aid, "cal_date": d, "result": result,
                         "certificate_ref": ref})
    rows.append({"asset_id": "DEMO-CAL-099", "cal_date": "2025-05-05", "result": "pass",
                 "certificate_ref": "CERT-DEMO-0099"})
    rows.append({"asset_id": "DEMO-CAL-099", "cal_date": "2024-05-05", "result": "pass",
                 "certificate_ref": "CERT-DEMO-0098"})
    return rows


def _write(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate(out_dir):
    """Write register.csv, history.csv, and planted.json into out_dir."""
    os.makedirs(out_dir, exist_ok=True)
    reg = register_rows()
    _write(os.path.join(out_dir, "register.csv"), REGISTER_COLS, reg)
    _write(os.path.join(out_dir, "history.csv"), HISTORY_COLS, history_rows(reg))
    with open(os.path.join(out_dir, "planted.json"), "w", encoding="utf-8") as fh:
        json.dump(PLANTED, fh, indent=2, sort_keys=True)
        fh.write("\n")
