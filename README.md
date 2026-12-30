# Guardrailed Text-to-SQL Semantic BI Copilot

Ask business questions in plain English over a sales table and get back the
generated SQL, the result rows, and chart-ready JSON — with a strict
read-only guardrail between any SQL text and the database.

Python 3.10+, standard library only (SQLite via `sqlite3`). No API keys,
no network calls: question planning is deterministic and rule based, so
every answer is reproducible and testable.

## Quick start

```bash
cd 10-text-to-sql-copilot

python3 -m text_to_sql --demo
python3 -m text_to_sql "total sales by region"
python3 -m text_to_sql "laptop sales in the west" --json
python3 -m text_to_sql --examples
python3 -m unittest discover -s tests -v
python3 -m unittest -v          # original top-level tests
```

Bring your own data (header: `order_date,region,product,quantity,amount`):

```bash
python3 -m text_to_sql --csv data/sample_sales.csv "monthly sales"
```

Run hand-written SQL through the same guardrail:

```bash
python3 -m text_to_sql --sql "SELECT region, SUM(amount) FROM sales GROUP BY region"
python3 -m text_to_sql --sql "DELETE FROM sales"   # blocked, exit code 1
```

## Supported questions

| Shape | Examples |
|---|---|
| Totals | `total sales`, `total revenue`, `how much did we sell` |
| Breakdowns | `total sales by region`, `sales by product`, `monthly sales` |
| Top-N | `top 3 products`, `best region` |
| Counts | `how many orders`, `order count by region` |
| Averages | `average order amount`, `average quantity` |
| Filters | `laptop sales in the west`, `total sales in march 2026`, `sales in 2026-03` |

Anything outside this set raises `UnsupportedQuestion` with examples,
instead of guessing. A wrong chart is worse than no chart.

## How it works

```
question ──► planner.plan() ──► PlannedQuery(sql, params)
                                      │
                          guardrail.validate_sql()
                                      │
                          sqlite3 execute(sql, params)
                                      │
                     rows + bar chart JSON + summary + share %
```

- **Planner** (`text_to_sql/planner.py`) — recognises the question shapes
  above, including region / product / month filters. Filter values are
  always bound parameters (`?`), never spliced into SQL text.
- **Guardrail** (`text_to_sql/guardrail.py`) — every statement, generated
  or hand-written, must be a single `SELECT`/`WITH`. It rejects write and
  DDL keywords (`DELETE`, `DROP`, `UPDATE`, `INSERT`, `ALTER`, `PRAGMA`,
  `ATTACH`, …), statement chaining with `;`, SQL comments, and
  `SELECT ... INTO`. String literals are blanked before the keyword scan,
  so `'delete me'` as a value is fine but cannot hide a keyword.
- **Database** (`text_to_sql/database.py`) — sample `sales` table plus a
  CSV loader for real exports.
- **Chart** (`text_to_sql/chart.py`) — library-neutral
  `{"type": "bar", "labels": [...], "values": [...]}` JSON, percentage
  share, numeric summary, and an ASCII bar chart for terminals.
- **Copilot** (`text_to_sql/copilot.py`) — the facade tying it together;
  generated SQL is re-validated before execution (defence in depth if the
  planner is ever swapped for a model).

## Library use

```python
from text_to_sql import Copilot

with Copilot() as copilot:
    result = copilot.ask("total sales by region")
    print(result["sql"], result["params"])
    print(result["chart"])          # {'type': 'bar', 'labels': [...], ...}
    print(result["share"])          # per-region percentage share
```

The original single-module API still works: `from copilot import ask,
run_sql, validate_sql, UnsafeQuery`, and `python3 copilot.py` runs the demo.

## Project layout

```
10-text-to-sql-copilot/
├── copilot.py                  # backward-compatible entry point
├── text_to_sql/
│   ├── __init__.py             # public API
│   ├── __main__.py             # python3 -m text_to_sql
│   ├── planner.py              # question -> parameterised SQL
│   ├── guardrail.py            # read-only SQL policy
│   ├── database.py             # sample DB + CSV loading
│   ├── chart.py                # chart JSON, summary, ASCII bars
│   ├── copilot.py              # facade
│   └── cli.py                  # command-line interface
├── data/
│   ├── sample_sales.csv
│   └── sample_questions.txt
├── tests/test_text_to_sql.py
└── test_copilot.py             # original tests
```

## Roadmap

- Schema-aware planning over arbitrary tables (semantic layer YAML).
- Optional model-backed planner behind the same guardrail and parameter
  binding, with the rule planner as fallback.
- Saved questions, scheduled digests, and row-level access policies.

## Web dashboard

Open `dashboard.html` in a browser. It is a single offline file with inline CSS/JavaScript: ask sample business questions, inspect generated SQL, view charts, and test the SQL guardrail.
## Quickstart (web app)

```bash
git clone <repo-url>
cd 10-text-to-sql-copilot
python3 app.py
# open http://localhost:8000
```

Docker:

```bash
docker build -t 10-text-to-sql-copilot .
docker run --rm -p 8000:8000 10-text-to-sql-copilot
```

## Local ML: intent classifier

A multinomial Naive Bayes classifier (pure standard library, trained
in-process on a small labelled set in `text_to_sql/intent.py`) routes
each question to an intent -- total, breakdown, top, count, average,
monthly or quantity -- with a confidence score. `POST /api/ask`
includes the prediction, `POST /api/intent {"question": "..."}`
returns it on its own, and confident predictions act as a fallback
when the rule planner does not recognise a paraphrase. Generated SQL
still passes the same read-only guardrail.


## Production notes

This live-wired MVP runs locally with `python3 app.py`; the dashboard calls the real `/api/*` endpoints, `/health` reports status, and `HOST`/`PORT`/`MAX_BODY_BYTES` configure the server. Enterprise production still requires a real database connection, SSO, row-level authorization and query auditing. No fake external integration is included.
