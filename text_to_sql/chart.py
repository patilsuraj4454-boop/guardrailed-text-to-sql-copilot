"""Chart-ready shaping of query results.

The copilot returns rows as ``(label, value)`` pairs; this module
turns them into the small JSON structures a front end needs, plus a
plain-text bar chart for terminal demos.  No charting library is
required -- the JSON is deliberately library-neutral.
"""

from __future__ import annotations


def _clean_value(value):
    """Round floats for display; keep ints as ints; None becomes 0."""
    if value is None:
        return 0
    if isinstance(value, float):
        return round(value, 2)
    return value


def bar_chart(rows, title: str = "") -> dict:
    """Return ``{"type": "bar", "labels": [...], "values": [...]}``."""
    labels = [str(row[0]) for row in rows]
    values = [_clean_value(row[1]) for row in rows]
    chart = {"type": "bar", "labels": labels, "values": values}
    if title:
        chart["title"] = title
    return chart


def summary(rows) -> dict:
    """Small numeric summary over the value column of *rows*."""
    values = [float(row[1]) for row in rows if row[1] is not None]
    if not values:
        return {"count": 0, "total": 0, "min": None, "max": None, "average": None}
    total = sum(values)
    return {
        "count": len(values),
        "total": round(total, 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "average": round(total / len(values), 2),
    }


def share(rows) -> list[dict]:
    """Each row with its percentage share of the total value."""
    total = sum(float(row[1]) for row in rows if row[1] is not None)
    result = []
    for label, value in rows:
        pct = round(float(value) / total * 100, 1) if total else 0.0
        result.append(
            {"label": str(label), "value": _clean_value(value), "share_pct": pct}
        )
    return result


def ascii_bars(rows, width: int = 40) -> str:
    """Render rows as a text bar chart (handy for CLI output)."""
    if not rows:
        return "(no rows)"
    values = [float(row[1] or 0) for row in rows]
    peak = max(values) if values else 0
    label_width = max(len(str(row[0])) for row in rows)
    lines = []
    for (label, value), numeric in zip(rows, values):
        bar_length = int(numeric / peak * width) if peak > 0 else 0
        bar = "#" * bar_length
        lines.append(f"{str(label):<{label_width}} | {bar:<{width}} {value}")
    return "\n".join(lines)
