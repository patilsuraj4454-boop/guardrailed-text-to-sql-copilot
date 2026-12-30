"""Copilot facade: question in, guarded SQL + rows + chart out."""

from __future__ import annotations

import sqlite3

from . import chart as chart_module
from .database import create_sample_db
from .guardrail import UnsafeQuery, validate_sql
from .intent import classify_intent
from .planner import UnsupportedQuestion, plan

__all__ = ["Copilot", "ask", "run_sql", "UnsafeQuery", "UnsupportedQuestion"]


class Copilot:
    """Stateful wrapper holding one database connection.

    >>> copilot = Copilot()
    >>> result = copilot.ask("total sales by region")
    >>> result["chart"]["labels"][0]
    'East'
    """

    def __init__(self, connection: sqlite3.Connection | None = None):
        self.connection = connection or create_sample_db()

    def ask(self, question: str) -> dict:
        """Answer a natural-language question.

        Returns a dict with the question, the generated SQL, the
        bound parameters, the result rows, a bar-chart structure and
        a numeric summary.  The generated SQL is still run through
        the guardrail -- defence in depth, in case the planner is
        ever replaced by a model.
        """
        planned = plan(question)
        sql = validate_sql(planned.sql)
        rows = self.connection.execute(sql, planned.params).fetchall()
        return {
            "question": question,
            "description": planned.description,
            "sql": sql,
            "params": planned.params,
            "rows": rows,
            "chart": chart_module.bar_chart(rows, title=planned.description),
            "summary": chart_module.summary(rows),
            "share": chart_module.share(rows),
            "intent": classify_intent(question),
        }

    def run_sql(self, sql: str, params: list | None = None) -> list[tuple]:
        """Run hand-written SQL, subject to the same guardrail."""
        return self.connection.execute(
            validate_sql(sql), params or []
        ).fetchall()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "Copilot":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()


def ask(question: str, con: sqlite3.Connection | None = None) -> dict:
    """One-shot helper: answer *question* (sample DB by default)."""
    return Copilot(con).ask(question)


def run_sql(sql: str, con: sqlite3.Connection | None = None) -> list[tuple]:
    """One-shot helper: run guarded hand-written SQL."""
    return Copilot(con).run_sql(sql)
