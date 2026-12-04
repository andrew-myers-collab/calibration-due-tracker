# calibration-due-tracker

[![ci](https://github.com/andrew-myers-collab/calibration-due-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/calibration-due-tracker/actions/workflows/ci.yml)

Measuring equipment must be calibrated at set intervals, and a missed due date is easy to miss in a spreadsheet. `caltrack` reads an equipment register and an optional calibration history, computes each due date with per-asset grace days, and reports what is overdue, in grace, or due soon. It also checks the register for bad dates, duplicates, and failed calibrations that stay in service. Python 3, standard library only.

## Quick start

```
python -m caltrack demo
python -m caltrack generate-sample --out samples
python -m caltrack due   --register samples/register.csv --history samples/history.csv --today 2026-03-01
python -m caltrack check --register samples/register.csv --history samples/history.csv --today 2026-03-01
python -m caltrack schedule --register samples/register.csv --month 2026-03 --today 2026-03-01
python -m unittest discover -s tests -t .
```

Global options `--today YYYY-MM-DD` (default: system date) and `--format text|json|md` (default: text) work before or after the command. Use `--window N` (default 30) with `check` and `due`.

Exit codes: `check` 0 = no ERROR, 1 = one or more ERROR. `due` 0 = nothing OVERDUE, 1 = one or more OVERDUE. `schedule` 0. All commands: 2 = usage error, unreadable file, missing column, or bad number (message on stderr as `error: <text>`). `demo` exits 1 by design.

## Sample output

`python -m caltrack demo` (today is fixed at 2026-03-01):

```
Checked 24 assets: 10 ERROR, 8 WARN
register.csv:1: CAL012 WARN DEMO-CAL-001: DUE_SOON: due 2026-03-15 in 14 days
register.csv:3: CAL010 ERROR DEMO-CAL-003: OVERDUE: due 2026-02-27, grace ended 2026-02-27
register.csv:4: CAL010 ERROR DEMO-CAL-004: OVERDUE: due 2025-12-01, grace ended 2025-12-01
...
history.csv:57: CAL042 ERROR DEMO-CAL-099: history row for an asset_id that is not in the register

Calibration due (window 30 days, today 2026-03-01)
  OVERDUE   DEMO-CAL-004  due 2025-12-01  -90 days  grace 0   QA Lab Lead
  OVERDUE   DEMO-CAL-005  due 2026-02-10  -19 days  grace 10  Maintenance Lead
  OVERDUE   DEMO-CAL-003  due 2026-02-27   -2 days  grace 0   Production Lead
  IN_GRACE  DEMO-CAL-009  due 2026-02-25   -4 days  grace 10  Production Lead
  IN_GRACE  DEMO-CAL-010  due 2026-02-28   -1 days  grace 7   QA Lab Lead
  DUE_SOON  DEMO-CAL-012  due 2026-03-01    0 days  grace 0   QA Lab Lead
  DUE_SOON  DEMO-CAL-001  due 2026-03-15   14 days  grace 0   QA Lab Lead
  DUE_SOON  DEMO-CAL-013  due 2026-03-30   29 days  grace 0   Production Lead
```

Finding line format: `<file>:<row>: <ID> <SEVERITY> <asset_id>: <message>`. The row is the 1-based data row (the header is row 0).

## File formats

UTF-8 CSV with a header. Dates are `YYYY-MM-DD`.

`register.csv` columns: `asset_id, description, location, owner, interval_months, grace_days, last_cal_date, last_result, certificate_ref, impact_ref, status, next_due_date`.

- `interval_months`: integer 1 to 60.
- `grace_days`: integer 0 to 60. Blank means 0.
- `last_result`: `pass`, `pass_adjusted`, or `fail`.
- `status`: `in_service`, `out_of_service`, or `retired`.
- `next_due_date`: optional. If present, it is compared with the computed due date (CAL013). The column itself may be absent.

`history.csv` columns: `asset_id, cal_date, result, certificate_ref`. If you give a history file, the latest `cal_date` per asset replaces `last_cal_date`, `last_result`, and `certificate_ref` from the register. If two rows share the latest date, the later file row wins.

Example row: `DEMO-CAL-001,Digital caliper 150 mm,Lab A,QA Lab Lead,12,0,2025-03-15,pass,CERT-DEMO-0001,,in_service,2026-03-15`

## Date and grace rules

- `add_months(d, n)` moves the month by n. If the target month is shorter, it uses the last day. Example: 2025-08-31 plus 6 months is 2026-02-28. 2024-02-29 plus 12 months is 2025-02-28.
- `due = add_months(last_cal_date, interval_months)`; `grace_end = due + grace_days`; `days_to_due = due - today`.
- Status of an `in_service` asset, first match wins: `OVERDUE` (today is after `grace_end`), `IN_GRACE` (today is after `due`, not after `grace_end`), `DUE_SOON` (`0 <= days_to_due <= window`; due today counts), `OK`.
- `out_of_service` and `retired` assets have no due status and are never OVERDUE.

Grace is a per-asset policy value that you set in the register. The tool has no default grace period; a blank value is 0.

## Checks

| ID | Severity | Meaning |
|---|---|---|
| CAL001 | ERROR | Required field missing or empty |
| CAL002 | ERROR | Bad date, interval or grace out of range, or value not in the allowed list. Later checks skip the row |
| CAL003 | ERROR | Duplicate `asset_id` (the later row is flagged) |
| CAL004 | ERROR | `last_cal_date` is after today |
| CAL010 | ERROR | Status OVERDUE |
| CAL011 | WARN | Status IN_GRACE |
| CAL012 | WARN | Status DUE_SOON |
| CAL013 | ERROR | `next_due_date` differs from the computed due date |
| CAL020 | ERROR | Result `fail`, asset `in_service`, and `impact_ref` empty |
| CAL021 | WARN | `certificate_ref` empty |
| CAL030 | WARN | Retired, but calibrated within the last `interval_months` months |
| CAL040 | ERROR | History given, and the asset has no history row |
| CAL041 | WARN | History given, and register `last_cal_date` differs from the latest history date |
| CAL042 | ERROR | History row for an `asset_id` not in the register (one finding per id) |

CAL001 and CAL002 read the raw register values, before history replaces them. History rows with a bad date or result get CAL002; a history row with no `asset_id` gets CAL001.

## Design notes

This follows the same pattern as `doc-control-linter`: a CSV register, `--today`, `--format text|json|md`, numbered checks with ERROR and WARN, one review-due report, and the same exit-code scheme. Rule code takes `today` as an argument and never reads the clock. Only the CLI default calls the system date. `generate-sample` also writes `planted.json`, which maps each asset id to the finding IDs the sample must produce; a test checks this.

Source of the idea: ISO 13485:2016 clause 7.6 (control of monitoring and measuring equipment), which 21 CFR Part 820 (QMSR, effective 2026-02-02) incorporates by reference. Related guidance: ISO/IEC 17025:2017 and ISO 10012 (the 2003 edition; a 2026 revision is reported, and the build could not confirm it on the ISO site, so check the current edition yourself).

## Limits

- The tool reads files only. It writes to no system and sends no reminders.
- It makes no claim of conformity to ISO 13485, ISO/IEC 17025, ISO 10012, or any other standard.
- It does not review certificate content, measurement uncertainty, or out-of-tolerance impact. For a failed calibration, it flags only a missing `impact_ref`. It does not decide whether product was affected.
- A duplicate `asset_id` row is flagged but left out of the `due` and `schedule` reports.
- Dates must fall between 1900 and 2100.

All data in this repository is synthetic. Asset ids, certificates, and roles are fake.

## License

MIT. See [LICENSE](LICENSE).
