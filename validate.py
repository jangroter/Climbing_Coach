#!/usr/bin/env python3
"""Check the data folder. Run after every change:  python3 validate.py

Needs only Python 3.9 or newer. Exit code 1 means there are errors to fix.
"""
import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from coach import rules, schema  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Check training data files.")
    ap.add_argument("--data", type=Path, default=ROOT / "data", help="data folder (default: data/)")
    ap.add_argument("--today", type=date.fromisoformat, default=date.today(), help=argparse.SUPPRESS)
    args = ap.parse_args()
    if not args.data.is_dir():
        print("No data folder yet. Start the dashboard once to create it.")
        return 1
    data = schema.load(args.data)
    issues = data.issues + rules.check_all(data, args.today)
    for i in sorted(issues, key=lambda i: (i.level != "error", i.file, i.row or 0)):
        print(i)
    errors = sum(i.level == "error" for i in issues)
    print("{} climber(s) checked: {} error(s), {} warning(s).".format(len(data.climbers), errors, len(issues) - errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
