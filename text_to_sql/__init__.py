"""Guardrailed Text-to-SQL semantic BI copilot.

Public API:
    Copilot            -- stateful question answerer
    ask(question)      -- one-shot question answering
    run_sql(sql)       -- guarded hand-written SQL
    validate_sql(sql)  -- the read-only guardrail itself
    plan(question)     -- question -> PlannedQuery(sql, params)
"""

from .copilot import Copilot, ask, run_sql
from .database import create_empty_db, create_sample_db, load_csv
from .guardrail import UnsafeQuery, is_safe, validate_sql
from .intent import IntentClassifier, classify_intent
from .planner import EXAMPLE_QUESTIONS, PlannedQuery, UnsupportedQuestion, plan

__all__ = [
    "Copilot",
    "ask",
    "run_sql",
    "validate_sql",
    "is_safe",
    "UnsafeQuery",
    "plan",
    "PlannedQuery",
    "UnsupportedQuestion",
    "EXAMPLE_QUESTIONS",
    "create_sample_db",
    "create_empty_db",
    "load_csv",
    "classify_intent",
    "IntentClassifier",
]

__version__ = "1.0.0"
