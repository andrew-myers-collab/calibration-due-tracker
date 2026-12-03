"""Command line interface. The only system-date call in the package is here."""
import argparse
import calendar
import sys
import tempfile
from datetime import date

from . import report, sample
from .core import HISTORY_COLS, REGISTER_REQUIRED, InputError, evaluate, read_csv
from .dates import parse_date


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(2)


def _date_arg(text):
    try:
        return parse_date(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc))


def _month_arg(text):
    try:
        first = parse_date(text + "-01")
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad month '{text}', use YYYY-MM")
    last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
    return first, last


def _window_arg(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad number '{text}'")
    if value < 0:
        raise argparse.ArgumentTypeError("window must be 0 or more")
    return value


def build_parser():
    # Global options work before and after the command.
    # The subcommand copies use SUPPRESS so they never overwrite a value set earlier.
    def add_global(p, suppress):
        d = argparse.SUPPRESS if suppress else None
        p.add_argument("--today", type=_date_arg, default=d, metavar="YYYY-MM-DD",
                       help="date to use as today (default: system date)")
        p.add_argument("--format", choices=["text", "json", "md"],
                       default=d if suppress else "text", help="report format")

    parser = _Parser(prog="caltrack", description="Calibration due-date tracker.")
    add_global(parser, False)
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)

    def files(p):
        add_global(p, True)
        p.add_argument("--register", required=True, metavar="FILE")
        p.add_argument("--history", metavar="FILE")

    for name in ("check", "due"):
        p = sub.add_parser(name, help=f"{name} report")
        files(p)
        p.add_argument("--window", type=_window_arg, default=30, help="days (default 30)")
    p = sub.add_parser("schedule", help="list calibrations that fall due in a range")
    files(p)
    p.add_argument("--month", type=_month_arg, metavar="YYYY-MM")
    p.add_argument("--from", dest="from_", type=_date_arg, metavar="DATE")
    p.add_argument("--to", type=_date_arg, metavar="DATE")
    p = sub.add_parser("generate-sample", help="write the synthetic sample files")
    add_global(p, True)
    p.add_argument("--out", required=True, metavar="DIR")
    p = sub.add_parser("demo", help="run check and due on the sample")
    add_global(p, True)
    return parser


def _load(args):
    register = read_csv(args.register, REGISTER_REQUIRED)
    history = read_csv(args.history, HISTORY_COLS) if args.history else None
    return evaluate(register, history, args.today, args.window,
                    args.register, args.history or "history.csv")


def _schedule_range(parser, args):
    if args.month and (args.from_ or args.to):
        parser.error("use --month or --from/--to, not both")
    if args.month:
        return args.month
    if args.from_ and args.to:
        if args.from_ > args.to:
            parser.error("--from is after --to")
        return args.from_, args.to
    parser.error("schedule needs --month or both --from and --to")


def _demo(args):
    today = args.today
    with tempfile.TemporaryDirectory() as tmp:
        sample.generate(tmp)
        register = read_csv(f"{tmp}/register.csv", REGISTER_REQUIRED)
        history = read_csv(f"{tmp}/history.csv", HISTORY_COLS)
    result = evaluate(register, history, today, 30)
    items = report.due_items(result.assets)
    fmt = args.format
    if fmt == "json":
        import json
        print(json.dumps({"check": json.loads(report.check_report(result, today, fmt)),
                          "due": json.loads(report.due_report(result.assets, today, 30, fmt))},
                         indent=2))
    else:
        print(report.check_report(result, today, fmt))
        print()
        print(report.due_report(result.assets, today, 30, fmt))
    return 1 if result.errors or any(a.state == "OVERDUE" for a in items) else 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "generate-sample":
            sample.generate(args.out)
            print(f"wrote register.csv, history.csv, planted.json to {args.out}")
            return 0
        if args.command == "demo":
            if args.today is None:
                args.today = parse_date(sample.SAMPLE_TODAY)
            return _demo(args)
        if args.today is None:
            args.today = date.today()  # the only system-date call
        if args.command == "schedule":
            start, end = _schedule_range(parser, args)
            args.window = 0
            result = _load(args)
            print(report.schedule_report(result.assets, start, end, args.format))
            return 0
        result = _load(args)
        if args.command == "check":
            print(report.check_report(result, args.today, args.format))
            return 1 if result.errors else 0
        print(report.due_report(result.assets, args.today, args.window, args.format))
        return 1 if any(a.state == "OVERDUE" for a in result.assets) else 0
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
