"""Command-line interface.

Examples:
    python3 -m text_to_sql "total sales by region"
    python3 -m text_to_sql --sql "SELECT region, SUM(amount) FROM sales GROUP BY region"
    python3 -m text_to_sql --demo
    python3 -m text_to_sql --csv data/sample_sales.csv "monthly sales"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .chart import ascii_bars
from .copilot import Copilot
from .database import create_empty_db, load_csv
from .guardrail import UnsafeQuery
from .planner import EXAMPLE_QUESTIONS, UnsupportedQuestion

DEMO_QUESTIONS = [
    "total sales by region",
    "total sales by product",
    "monthly sales",
    "top 2 products",
    "laptop sales in the west",
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="text-to-sql",
        description="Ask business questions over the sample sales table.",
    )
    parser.add_argument("question", nargs="*", help="question in plain English")
    parser.add_argument("--sql", help="run hand-written read-only SQL instead")
    parser.add_argument("--csv", help="load sales rows from this CSV file")
    parser.add_argument("--demo", action="store_true", help="run demo questions")
    parser.add_argument("--json", action="store_true", help="print JSON output")
    parser.add_argument(
        "--examples", action="store_true", help="list supported questions"
    )
    return parser


def _make_copilot(csv_path: str | None) -> Copilot:
    if csv_path:
        connection = create_empty_db()
        load_csv(connection, Path(csv_path))
        return Copilot(connection)
    return Copilot()


def _print_result(result: dict, as_json: bool) -> None:
    if as_json:
        printable = {**result, "rows": [list(row) for row in result["rows"]]}
        print(json.dumps(printable, indent=2))
        return
    print(f"Q: {result['question']}")
    print(f"SQL: {result['sql']}  params={result['params']}")
    print(ascii_bars(result["rows"]))
    print()


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.examples:
        print("Supported questions, for example:")
        for example in EXAMPLE_QUESTIONS:
            print(f"  - {example}")
        return 0

    copilot = _make_copilot(args.csv)
    try:
        if args.sql:
            rows = copilot.run_sql(args.sql)
            print(json.dumps([list(row) for row in rows], indent=2))
            return 0

        questions = DEMO_QUESTIONS if args.demo else [" ".join(args.question)]
        if not args.demo and not questions[0].strip():
            build_parser().print_help()
            return 2

        for question in questions:
            _print_result(copilot.ask(question), args.json)

        if args.demo:
            try:
                copilot.run_sql("DELETE FROM sales")
            except UnsafeQuery as exc:
                print(f"Guardrail blocked a write attempt: {exc}")
        return 0
    except (UnsafeQuery, UnsupportedQuestion) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        copilot.close()


if __name__ == "__main__":
    raise SystemExit(main())
