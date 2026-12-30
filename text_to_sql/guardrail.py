"""Read-only SQL guardrail.

Every statement that reaches the database passes through
:func:`validate_sql` first, whether it was generated from a natural
language question or typed by hand.  The policy is deliberately small
and strict:

* exactly one statement (no ``;`` chaining),
* it must start with ``SELECT`` or ``WITH``,
* no write / DDL / administration keywords anywhere in the statement,
* no ``SELECT ... INTO`` (which creates a table),
* comments are rejected, because they are a classic way to smuggle a
  second statement past a naive checker.

String literals are blanked out before the keyword scan so that a
value such as ``'delete me'`` does not trigger a false positive, while
a keyword hidden inside a literal cannot execute anyway.
"""

from __future__ import annotations

import re

#: Keywords that are never allowed in a read-only analytics query.
BLOCKED_KEYWORDS = frozenset(
    {
        "DELETE",
        "DROP",
        "UPDATE",
        "INSERT",
        "ALTER",
        "TRUNCATE",
        "ATTACH",
        "DETACH",
        "PRAGMA",
        "REPLACE",
        "CREATE",
        "VACUUM",
        "REINDEX",
        "GRANT",
        "REVOKE",
        "ANALYZE",
    }
)

#: Statement starters that are read-only.
ALLOWED_STARTERS = ("SELECT", "WITH")

_STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")
_WORD = re.compile(r"[A-Za-z_]+")


class UnsafeQuery(ValueError):
    """Raised when a statement fails the read-only guardrail."""


def _blank_string_literals(sql: str) -> str:
    """Replace every string literal with an empty literal.

    This keeps offsets roughly stable while removing any keywords that
    appear inside quoted values from the scan.
    """
    return _STRING_LITERAL.sub("''", sql)


def _tokens(sql: str) -> list[str]:
    """Upper-cased word tokens of *sql*, ignoring string literals."""
    return _WORD.findall(_blank_string_literals(sql).upper())


def validate_sql(sql: str) -> str:
    """Return the cleaned statement, or raise :class:`UnsafeQuery`.

    The returned value is the original statement with surrounding
    whitespace and one optional trailing semicolon removed, so callers
    can execute exactly what was validated.
    """
    if sql is None or not str(sql).strip():
        raise UnsafeQuery("empty query")

    body = str(sql).strip()
    if body.endswith(";"):
        body = body[:-1].rstrip()

    if ";" in _blank_string_literals(body):
        raise UnsafeQuery("multiple statements are not allowed")
    if "--" in body or "/*" in body:
        raise UnsafeQuery("SQL comments are not allowed")

    tokens = _tokens(body)
    if not tokens:
        raise UnsafeQuery("empty query")
    if tokens[0] not in ALLOWED_STARTERS:
        raise UnsafeQuery("only SELECT queries are allowed")

    blocked = [token for token in tokens if token in BLOCKED_KEYWORDS]
    if blocked:
        raise UnsafeQuery(f"blocked keyword: {blocked[0]}")
    if "INTO" in tokens:
        raise UnsafeQuery("SELECT INTO is not allowed")

    return body


def is_safe(sql: str) -> bool:
    """True when *sql* passes the guardrail (never raises)."""
    try:
        validate_sql(sql)
    except UnsafeQuery:
        return False
    return True
