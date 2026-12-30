"""Natural-language question planner.

The planner is rule based and fully deterministic: it recognises a
small, documented set of business questions about the ``sales`` table
and turns each one into a parameterised ``SELECT``.  Anything it does
not understand raises :class:`UnsupportedQuestion` with examples,
instead of guessing -- a wrong chart is worse than no chart.

Recognised shapes (case-insensitive):

* totals        -- "total sales", "total revenue", "how much did we sell"
* breakdowns    -- "... by region", "... by product", "... by month"
* top-N         -- "top 3 products", "best region"
* counts        -- "how many orders", "order count by region"
* averages      -- "average order amount", "average quantity by product"
* filters       -- a region name ("in the west"), a product name
                   ("laptop sales"), or a month ("in 2026-03",
                   "in march 2026") can narrow any of the above.

Filter values are always returned as bound parameters, never spliced
into the SQL text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

REGIONS = ("north", "south", "east", "west")
PRODUCTS = ("laptop", "phone", "tablet")

MONTH_NAMES = {
    "january": "01",
    "february": "02",
    "march": "03",
    "april": "04",
    "may": "05",
    "june": "06",
    "july": "07",
    "august": "08",
    "september": "09",
    "october": "10",
    "november": "11",
    "december": "12",
}

EXAMPLE_QUESTIONS = [
    "total sales",
    "total sales by region",
    "top 3 products by revenue",
    "monthly sales",
    "how many orders by region",
    "average order amount",
    "laptop sales in the west",
    "total sales in march 2026",
]


class UnsupportedQuestion(ValueError):
    """Raised when a question is outside the supported set."""


@dataclass
class PlannedQuery:
    """A generated statement plus its bound parameters."""

    sql: str
    params: list = field(default_factory=list)
    description: str = ""


def _find_filters(question: str) -> tuple[list[str], list, list[str]]:
    """Extract region / product / month filters from the question."""
    clauses: list[str] = []
    params: list = []
    notes: list[str] = []

    for region in REGIONS:
        if re.search(rf"\b{region}\b", question):
            clauses.append("region = ?")
            params.append(region.title())
            notes.append(f"region={region.title()}")
            break

    for product in PRODUCTS:
        # "by product" / "top products" name the grouping, not a filter.
        if re.search(rf"\b{product}s?\b", question) and "by product" not in question:
            if f"top" not in question.split(product)[0][-12:]:
                clauses.append("product = ?")
                params.append(product.title())
                notes.append(f"product={product.title()}")
            break

    month_match = re.search(r"\b(20\d{2})-(0[1-9]|1[0-2])\b", question)
    if month_match:
        clauses.append("substr(order_date, 1, 7) = ?")
        params.append(month_match.group(0))
        notes.append(f"month={month_match.group(0)}")
    else:
        for name, number in MONTH_NAMES.items():
            named = re.search(rf"\b{name}\s+(20\d{{2}})\b", question)
            if named:
                value = f"{named.group(1)}-{number}"
                clauses.append("substr(order_date, 1, 7) = ?")
                params.append(value)
                notes.append(f"month={value}")
                break

    return clauses, params, notes


def _where(clauses: list[str]) -> str:
    return f" WHERE {' AND '.join(clauses)}" if clauses else ""


def plan(question: str) -> PlannedQuery:
    """Turn a business question into a parameterised SELECT."""
    if not question or not question.strip():
        raise UnsupportedQuestion("empty question")

    q = " ".join(question.lower().split()).rstrip("?.! ")
    clauses, params, notes = _find_filters(q)
    where = _where(clauses)
    suffix = f" ({', '.join(notes)})" if notes else ""

    # --- top-N -------------------------------------------------------
    top_match = re.search(r"\btop\s+(\d+)\b", q)
    superlative = ("best" in q or "highest" in q) and (
        "region" in q or "product" in q
    )
    if top_match or superlative:
        limit = int(top_match.group(1)) if top_match else 1
        if limit < 1 or limit > 100:
            raise UnsupportedQuestion("top N must be between 1 and 100")
        dimension = "region" if "region" in q else "product"
        sql = (
            f"SELECT {dimension} AS label, SUM(amount) AS value FROM sales"
            f"{where} GROUP BY {dimension} ORDER BY value DESC LIMIT ?"
        )
        return PlannedQuery(
            sql=sql,
            params=[*params, limit],
            description=f"top {limit} {dimension}s by revenue{suffix}",
        )

    # --- breakdowns --------------------------------------------------
    if "by region" in q:
        metric = "COUNT(*)" if ("order" in q or "count" in q) else "SUM(amount)"
        sql = (
            f"SELECT region AS label, {metric} AS value FROM sales"
            f"{where} GROUP BY region ORDER BY value DESC"
        )
        return PlannedQuery(sql, params, f"{metric} by region{suffix}")

    if "by product" in q:
        metric = "COUNT(*)" if ("order" in q or "count" in q) else "SUM(amount)"
        sql = (
            f"SELECT product AS label, {metric} AS value FROM sales"
            f"{where} GROUP BY product ORDER BY value DESC"
        )
        return PlannedQuery(sql, params, f"{metric} by product{suffix}")

    if "by month" in q or "monthly" in q or "per month" in q:
        sql = (
            "SELECT substr(order_date, 1, 7) AS label, SUM(amount) AS value "
            f"FROM sales{where} GROUP BY label ORDER BY label"
        )
        return PlannedQuery(sql, params, f"monthly revenue{suffix}")

    # --- single-number questions ------------------------------------
    if "how many orders" in q or "order count" in q or "number of orders" in q:
        sql = f"SELECT 'orders' AS label, COUNT(*) AS value FROM sales{where}"
        return PlannedQuery(sql, params, f"order count{suffix}")

    if "average" in q or "avg" in q:
        column = "quantity" if "quantity" in q else "amount"
        sql = (
            f"SELECT 'average_{column}' AS label, AVG({column}) AS value "
            f"FROM sales{where}"
        )
        return PlannedQuery(sql, params, f"average {column}{suffix}")

    if "quantity" in q or "units" in q:
        sql = (
            "SELECT 'total_quantity' AS label, SUM(quantity) AS value "
            f"FROM sales{where}"
        )
        return PlannedQuery(sql, params, f"total quantity{suffix}")

    if re.search(r"\b(total|revenue|sales|sold|income)\b", q):
        sql = (
            "SELECT 'total_sales' AS label, SUM(amount) AS value "
            f"FROM sales{where}"
        )
        return PlannedQuery(sql, params, f"total revenue{suffix}")

    # --- local ML fallback: Naive Bayes intent routing -----------
    from .intent import classify_intent

    prediction = classify_intent(q)
    if prediction["confidence"] >= 0.55:
        intent = prediction["intent"]
        dimension = "region" if "region" in q else "product"
        fallback = {
            "total": ("SELECT 'total_sales' AS label, SUM(amount) AS value "
                      f"FROM sales{where}", params),
            "count": ("SELECT 'orders' AS label, COUNT(*) AS value "
                      f"FROM sales{where}", params),
            "average": ("SELECT 'average_amount' AS label, AVG(amount) AS value "
                        f"FROM sales{where}", params),
            "quantity": ("SELECT 'total_quantity' AS label, SUM(quantity) AS value "
                         f"FROM sales{where}", params),
            "monthly": ("SELECT substr(order_date, 1, 7) AS label, "
                        "SUM(amount) AS value FROM sales"
                        f"{where} GROUP BY label ORDER BY label", params),
            "breakdown": (f"SELECT {dimension} AS label, SUM(amount) AS value "
                          f"FROM sales{where} GROUP BY {dimension} "
                          "ORDER BY value DESC", params),
            "top": (f"SELECT {dimension} AS label, SUM(amount) AS value "
                    f"FROM sales{where} GROUP BY {dimension} "
                    "ORDER BY value DESC LIMIT ?", [*params, 3]),
        }
        if intent in fallback:
            sql, sql_params = fallback[intent]
            return PlannedQuery(
                sql, sql_params,
                f"{intent} (intent confidence "
                f"{prediction['confidence']:.2f}){suffix}",
            )

    examples = "; ".join(EXAMPLE_QUESTIONS[:4])
    raise UnsupportedQuestion(
        f"unsupported question: {question!r}. Try one of: {examples}"
    )


def question_to_sql(question: str) -> str:
    """SQL text for a question (parameters are available via plan())."""
    return plan(question).sql
