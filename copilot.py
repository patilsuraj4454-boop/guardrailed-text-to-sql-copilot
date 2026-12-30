"""Backward-compatible entry point.

The implementation lives in the :mod:`text_to_sql` package; this
module re-exports the original names so existing imports such as
``from copilot import ask, run_sql, validate_sql, UnsafeQuery``
keep working, and ``python3 copilot.py`` runs the demo.
"""

from text_to_sql import (  # noqa: F401
    Copilot,
    UnsafeQuery,
    UnsupportedQuestion,
    ask,
    create_sample_db,
    plan,
    run_sql,
    validate_sql,
)
from text_to_sql.planner import question_to_sql  # noqa: F401

if __name__ == "__main__":
    from text_to_sql.cli import main

    raise SystemExit(main(["--demo"]))
