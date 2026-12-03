"""Build text, JSON, and Markdown reports. Each function returns a string."""
import json

ORDER = {"OVERDUE": 0, "IN_GRACE": 1, "DUE_SOON": 2}


def _md_table(headers, rows):
    def cell(v):
        return str(v).replace("|", "\\|")
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(cell(v) for v in r) + " |" for r in rows]
    return "\n".join(out)


def _dump(obj):
    return json.dumps(obj, indent=2)


def check_report(result, today, fmt):
    summary = f"Checked {result.rows} assets: {result.errors} ERROR, {result.warnings} WARN"
    if fmt == "json":
        return _dump({
            "today": str(today), "checked": result.rows,
            "errors": result.errors, "warnings": result.warnings,
            "findings": [vars(f) for f in result.findings],
        })
    if fmt == "md":
        text = f"# Calibration check (today {today})\n\n{summary}\n"
        if result.findings:
            rows = [(f.file, f.row, f.id, f.severity, f.asset_id, f.message)
                    for f in result.findings]
            text += "\n" + _md_table(["File", "Row", "ID", "Severity", "Asset", "Message"], rows)
        return text
    return "\n".join([summary] + [f.line() for f in result.findings])


def due_items(assets):
    """Return OVERDUE, IN_GRACE, and DUE_SOON assets in report order."""
    items = [a for a in assets if a.state in ORDER]
    return sorted(items, key=lambda a: (ORDER[a.state], a.due, a.asset_id))


def _counts(assets):
    counts = {"OVERDUE": 0, "IN_GRACE": 0, "DUE_SOON": 0, "OK": 0,
              "out_of_service": 0, "retired": 0}
    for a in assets:
        counts[a.state or a.status] += 1
    return counts


def due_report(assets, today, window, fmt):
    items = due_items(assets)
    title = f"Calibration due (window {window} days, today {today})"
    if fmt == "json":
        return _dump({
            "today": str(today), "window_days": window, "counts": _counts(assets),
            "items": [{"asset_id": a.asset_id, "status": a.state, "due": str(a.due),
                       "days_to_due": a.days_to_due, "grace_days": a.grace_days,
                       "grace_end": str(a.grace_end), "owner": a.owner,
                       "description": a.description} for a in items],
        })
    if fmt == "md":
        rows = [(a.state, a.asset_id, a.due, a.days_to_due, a.grace_days, a.owner,
                 a.description) for a in items]
        text = f"# {title}\n\n"
        if rows:
            text += _md_table(["Status", "Asset", "Due", "Days to due", "Grace days",
                               "Owner", "Description"], rows)
        else:
            text += "Nothing is overdue, in grace, or due soon."
        return text
    lines = [title]
    for a in items:
        lines.append(f"  {a.state:<10}{a.asset_id}  due {a.due}  {a.days_to_due:>3} days"
                     f"  grace {a.grace_days:<4}{a.owner}")
    if not items:
        lines.append("  (nothing overdue, in grace, or due soon)")
    return "\n".join(lines)


def schedule_items(assets, start, end):
    """Return non-retired assets with a due date in [start, end], by due date."""
    items = [a for a in assets if a.status != "retired" and start <= a.due <= end]
    return sorted(items, key=lambda a: (a.due, a.asset_id))


def schedule_report(assets, start, end, fmt):
    items = schedule_items(assets, start, end)
    title = f"Calibration schedule {start} to {end}"
    rows = [(a.asset_id, a.due, a.state or a.status.upper(), a.location, a.owner,
             a.description) for a in items]
    if fmt == "json":
        return _dump({
            "from": str(start), "to": str(end),
            "items": [{"asset_id": r[0], "due": str(r[1]), "status": r[2],
                       "location": r[3], "owner": r[4], "description": r[5]}
                      for r in rows],
        })
    if fmt == "md":
        text = f"# {title}\n\n"
        if rows:
            text += _md_table(["Asset", "Due", "Status", "Location", "Owner", "Description"], rows)
        else:
            text += "No calibrations fall due in this range."
        return text
    lines = [title]
    for r in rows:
        lines.append(f"  {r[1]}  {r[0]}  {r[2]:<15}{r[3]}  {r[4]}")
    if not rows:
        lines.append("  (none)")
    return "\n".join(lines)
