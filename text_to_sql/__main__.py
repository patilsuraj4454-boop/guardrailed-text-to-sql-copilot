"""Allow ``python3 -m text_to_sql ...``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
