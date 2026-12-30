"""Sample sales database used by the demo and the tests.

The schema is intentionally small -- one ``sales`` fact table -- so the
interesting part of the project (question planning plus the guardrail)
stays visible.  :func:`load_csv` shows how a real deployment would
bring its own data in without changing any other module.
"""

from __future__ import annotations

import csv
import io
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
    id         INTEGER PRIMARY KEY,
    order_date TEXT    NOT NULL,   -- ISO date, YYYY-MM-DD
    region     TEXT    NOT NULL,
    product    TEXT    NOT NULL,
    quantity   INTEGER NOT NULL,
    amount     REAL    NOT NULL    -- revenue in rupees
)
"""

#: (order_date, region, product, quantity, amount)
SAMPLE_ROWS: list[tuple[str, str, str, int, float]] = [
    ("2026-01-05", "West", "Laptop", 2, 120000),
    ("2026-01-12", "East", "Phone", 5, 75000),
    ("2026-02-03", "West", "Phone", 3, 45000),
    ("2026-02-18", "North", "Laptop", 1, 60000),
    ("2026-03-02", "South", "Tablet", 4, 80000),
    ("2026-03-15", "West", "Tablet", 2, 40000),
    ("2026-03-20", "East", "Laptop", 3, 180000),
    ("2026-04-01", "North", "Phone", 6, 90000),
]

INSERT_SQL = (
    "INSERT INTO sales (order_date, region, product, quantity, amount) "
    "VALUES (?, ?, ?, ?, ?)"
)


def create_sample_db(path: str = ":memory:") -> sqlite3.Connection:
    """Create a database pre-loaded with the sample sales rows."""
    connection = sqlite3.connect(path)
    connection.execute(SCHEMA)
    connection.executemany(INSERT_SQL, SAMPLE_ROWS)
    connection.commit()
    return connection


def create_empty_db(path: str = ":memory:") -> sqlite3.Connection:
    """Create a database with the schema but no rows."""
    connection = sqlite3.connect(path)
    connection.execute(SCHEMA)
    connection.commit()
    return connection


def load_csv(connection: sqlite3.Connection, source: str | Path) -> int:
    """Load sales rows from CSV text or a CSV file path.

    Expected header: ``order_date,region,product,quantity,amount``.
    Returns the number of rows inserted.  Values are bound as
    parameters, never interpolated into SQL text.
    """
    if isinstance(source, Path) or "\n" not in str(source):
        text = Path(source).read_text(encoding="utf-8")
    else:
        text = str(source)

    reader = csv.DictReader(io.StringIO(text))
    required = {"order_date", "region", "product", "quantity", "amount"}
    if reader.fieldnames is None or not required.issubset(
        {name.strip() for name in reader.fieldnames}
    ):
        raise ValueError(
            "CSV must have header: order_date,region,product,quantity,amount"
        )

    rows = []
    for line_number, row in enumerate(reader, start=2):
        try:
            rows.append(
                (
                    row["order_date"].strip(),
                    row["region"].strip(),
                    row["product"].strip(),
                    int(row["quantity"]),
                    float(row["amount"]),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"bad CSV row on line {line_number}: {row!r}") from exc

    connection.executemany(INSERT_SQL, rows)
    connection.commit()
    return len(rows)


def distinct_values(connection: sqlite3.Connection, column: str) -> list[str]:
    """Sorted distinct values of a text column (region / product)."""
    if column not in ("region", "product"):
        raise ValueError(f"unsupported column: {column}")
    cursor = connection.execute(
        f"SELECT DISTINCT {column} FROM sales ORDER BY {column}"
    )
    return [row[0] for row in cursor.fetchall()]
