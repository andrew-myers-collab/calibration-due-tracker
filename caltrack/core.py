"""Read the register and history, compute due dates, run checks CAL001-CAL042.

Every function takes `today` as an argument. Nothing here reads the system clock.
"""
import csv
import re
from dataclasses import dataclass
from datetime import timedelta

from .dates import add_months, parse_date

REGISTER_COLS = [
    "asset_id", "description", "location", "owner", "interval_months",
    "grace_days", "last_cal_date", "last_result", "certificate_ref",
    "impact_ref", "status", "next_due_date",
]
# next_due_date is optional as a column; every other column must exist.
REGISTER_REQUIRED = [c for c in REGISTER_COLS if c != "next_due_date"]
HISTORY_COLS = ["asset_id", "cal_date", "result", "certificate_ref"]
REQUIRED_FIELDS = ["asset_id", "description", "owner", "interval_months",
                   "last_cal_date", "last_result", "status"]
RESULTS = ("pass", "pass_adjusted", "fail")
STATUSES = ("in_service", "out_of_service", "retired")


class InputError(Exception):
    """An input file cannot be used. The CLI maps this to exit code 2."""


@dataclass
class Finding:
    file: str
    row: int
    id: str
    severity: str
    asset_id: str
    message: str

    def line(self):
        return (f"{self.file}:{self.row}: {self.id} {self.severity} "
                f"{self.asset_id}: {self.message}")


@dataclass
class Asset:
    row: int
    asset_id: str
    description: str
    location: str
    owner: str
    interval_months: int
    grace_days: int
    last_cal_date: object
    last_result: str
    certificate_ref: str
    impact_ref: str
    status: str
    due: object
    grace_end: object
    days_to_due: int
    state: object  # OVERDUE, IN_GRACE, DUE_SOON, OK, or None


@dataclass
class CheckResult:
    rows: int
    assets: list
    findings: list

    @property
    def errors(self):
        return sum(1 for f in self.findings if f.severity == "ERROR")

    @property
    def warnings(self):
        return sum(1 for f in self.findings if f.severity == "WARN")


def read_csv(path, required):
    """Return a list of stripped dict rows. Raise InputError on any problem."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.reader(fh)
            header = [c.strip() for c in (next(reader, None) or [])]
            missing = [c for c in required if c not in header]
            if missing:
                raise InputError(f"{path}: missing column: {', '.join(missing)}")
            rows = []
            for raw in reader:
                if not any(cell.strip() for cell in raw):
                    continue
                cells = [c.strip() for c in raw] + [""] * len(header)
                rows.append(dict(zip(header, cells)))
            return rows
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc


def due_state(status, due, grace_days, today, window):
    """Return the due state of an asset. Only in_service assets have one."""
    if status != "in_service":
        return None
    grace_end = due + timedelta(days=grace_days)
    if today > grace_end:
        return "OVERDUE"
    if today > due:
        return "IN_GRACE"
    if 0 <= (due - today).days <= window:
        return "DUE_SOON"
    return "OK"


def _parse_int(text, low, high):
    if not re.fullmatch(r"\d+", text) or not low <= int(text) <= high:
        raise ValueError
    return int(text)


def _history_latest(hist, reg_ids, hist_file):
    """Return (latest row per asset, findings). The last file row wins a date tie."""
    latest, findings, orphans = {}, [], set()
    for i, h in enumerate(hist, 1):
        aid = h.get("asset_id", "")

        def add(fid, msg, aid=aid, i=i):
            findings.append(Finding(hist_file, i, fid, "ERROR", aid, msg))

        if not aid:
            add("CAL001", "asset_id is missing")
            continue
        try:
            d = parse_date(h.get("cal_date", ""))
        except ValueError as exc:
            add("CAL002", f"cal_date: {exc}")
            continue
        result = h.get("result", "")
        if result not in RESULTS:
            add("CAL002", f"result '{result}' is not allowed")
            continue
        if aid not in reg_ids:
            if aid not in orphans:
                orphans.add(aid)
                add("CAL042", "history row for an asset_id that is not in the register")
            continue
        if aid not in latest or d >= latest[aid][0]:
            latest[aid] = (d, result, h.get("certificate_ref", ""))
    return latest, findings


def evaluate(register, history, today, window=30,
             reg_file="register.csv", hist_file="history.csv"):
    """Run all checks. `history` is None when no history file is given."""
    findings, assets, seen = [], [], set()
    reg_ids = {r.get("asset_id", "") for r in register}
    latest, hist_findings = ({}, [])
    if history is not None:
        latest, hist_findings = _history_latest(history, reg_ids, hist_file)

    for i, r in enumerate(register, 1):
        aid = r.get("asset_id", "")

        def add(fid, sev, msg, aid=aid, i=i):
            findings.append(Finding(reg_file, i, fid, sev, aid, msg))

        missing = [c for c in REQUIRED_FIELDS if not r.get(c, "")]
        if missing:
            add("CAL001", "ERROR", f"required field missing: {', '.join(missing)}")
        bad = []
        dates = {}
        for col in ("last_cal_date", "next_due_date"):
            if r.get(col, ""):
                try:
                    dates[col] = parse_date(r[col])
                except ValueError as exc:
                    bad.append(f"{col}: {exc}")
        interval = grace = 0
        try:
            if r.get("interval_months", ""):
                interval = _parse_int(r["interval_months"], 1, 60)
        except ValueError:
            bad.append(f"interval_months '{r['interval_months']}' is not 1-60")
        try:
            if r.get("grace_days", ""):
                grace = _parse_int(r["grace_days"], 0, 60)
        except ValueError:
            bad.append(f"grace_days '{r['grace_days']}' is not 0-60")
        for col, allowed in (("last_result", RESULTS), ("status", STATUSES)):
            if r.get(col, "") and r[col] not in allowed:
                bad.append(f"{col} '{r[col]}' is not allowed")
        if bad:
            add("CAL002", "ERROR", "; ".join(bad))

        is_dup = bool(aid) and aid in seen
        if aid:
            seen.add(aid)
        if missing or bad:
            continue

        if is_dup:
            add("CAL003", "ERROR", "duplicate asset_id")
        last, result, cert = dates["last_cal_date"], r["last_result"], r["certificate_ref"]
        reg_last = last
        if history is not None:
            h = latest.get(aid)
            if h is None:
                add("CAL040", "ERROR", "no history row for this asset")
            else:
                last, result, cert = h
                if last != reg_last:
                    add("CAL041", "WARN",
                        f"register last_cal_date {reg_last} differs from latest history date {last}")
        if last > today:
            add("CAL004", "ERROR", f"last_cal_date {last} is after today {today}")

        status = r["status"]
        due = add_months(last, interval)
        grace_end = due + timedelta(days=grace)
        days = (due - today).days
        state = due_state(status, due, grace, today, window)
        if state == "OVERDUE":
            add("CAL010", "ERROR", f"OVERDUE: due {due}, grace ended {grace_end}")
        elif state == "IN_GRACE":
            add("CAL011", "WARN", f"IN_GRACE: due {due}, grace ends {grace_end}")
        elif state == "DUE_SOON":
            add("CAL012", "WARN", f"DUE_SOON: due {due} in {days} days")
        if "next_due_date" in dates and dates["next_due_date"] != due:
            add("CAL013", "ERROR",
                f"next_due_date {dates['next_due_date']} differs from computed {due}")
        if result == "fail" and status == "in_service" and not r["impact_ref"]:
            add("CAL020", "ERROR", "failed calibration, asset in service, impact_ref is empty")
        if not cert:
            add("CAL021", "WARN", "certificate_ref is empty")
        if status == "retired" and last >= add_months(today, -interval):
            add("CAL030", "WARN",
                f"retired, but last calibrated {last} within the last {interval} months; confirm intent")

        if not is_dup:
            assets.append(Asset(i, aid, r["description"], r.get("location", ""), r["owner"],
                                interval, grace, last, result, cert, r.get("impact_ref", ""),
                                status, due, grace_end, days, state))
    return CheckResult(len(register), assets, findings + hist_findings)
