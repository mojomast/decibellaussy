from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from .core import plan_from_dict
except ImportError:  # Allows `python python/decibella/cli.py` from extension glue.
    from core import plan_from_dict


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Decibella local noise-dose planner")
    parser.add_argument("input", nargs="?", help="JSON plan file; stdin is used when omitted")
    parser.add_argument("--pretty", action="store_true", help="pretty-print JSON")
    args = parser.parse_args(argv)

    if args.input:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    else:
        payload = json.load(sys.stdin)
    report = plan_from_dict(payload)
    json.dump(report, sys.stdout, indent=2 if args.pretty else None, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
