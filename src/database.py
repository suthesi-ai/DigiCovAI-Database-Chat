from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

ALLOWED_TABLES = {"customers", "products", "orders", "order_items"}


def build_database(sql_path: str | Path, db_path: str | Path) -> None:
    """Create the SQLite database from shop.sql. Never overwrite an existing DB."""
    sql_path = Path(sql_path)
    db_path = Path(db_path)
    if not sql_path.is_file():
        raise FileNotFoundError(f"SQL source file not found: {sql_path}")
    if db_path.exists():
        raise FileExistsError(
            f"{db_path} already exists. Delete or rename it yourself if you intend to rebuild it."
        )

    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(sql_path.read_text(encoding="utf-8"))
        connection.commit()
    except Exception:
        connection.rollback()
        connection.close()
        db_path.unlink(missing_ok=True)
        raise
    finally:
        try:
            connection.close()
        except Exception:
            pass


def get_schema(db_path: str | Path) -> str:
    """Return schema for the four application tables only."""
    uri = f"{Path(db_path).resolve().as_uri()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        rows = connection.execute(
            """
            SELECT name, sql
            FROM sqlite_master
            WHERE type = 'table' AND name IN
                ('customers', 'products', 'orders', 'order_items')
            ORDER BY name
            """
        ).fetchall()
    if len(rows) != 4:
        raise RuntimeError("Database is missing one or more required shop tables.")
    return "\n\n".join(sql for _, sql in rows)


def _read_only_authorizer(action: int, arg1: str | None, arg2: str | None,
                          database_name: str | None, trigger_name: str | None) -> int:
    """Allow only SELECT-related SQLite operations on the four shop tables."""
    allowed_actions = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }
    recursive = getattr(sqlite3, "SQLITE_RECURSIVE", None)
    if recursive is not None:
        allowed_actions.add(recursive)

    if action not in allowed_actions:
        return sqlite3.SQLITE_DENY

    if action == sqlite3.SQLITE_READ and arg1 not in ALLOWED_TABLES:
        return sqlite3.SQLITE_DENY

    # Block extension-loading and other potentially unsafe SQL functions.
    if action == sqlite3.SQLITE_FUNCTION:
        function_name = (arg2 or arg1 or "").lower()
        if function_name in {"load_extension", "writefile", "readfile"}:
            return sqlite3.SQLITE_DENY

    return sqlite3.SQLITE_OK


def execute_read_only(db_path: str | Path, sql: str,
                      max_rows: int = 200, timeout_seconds: float = 5.0
                      ) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Execute one validated SELECT query using a read-only SQLite connection."""
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("The model did not provide an SQL query.")

    uri = f"{Path(db_path).resolve().as_uri()}?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=timeout_seconds)
    try:
        connection.execute("PRAGMA query_only = ON")
        connection.set_authorizer(_read_only_authorizer)
        # Abort expensive or runaway queries.
        connection.set_progress_handler(lambda: 1, 100_000)

        cursor = connection.execute(sql)  # sqlite3.execute rejects multiple statements
        if cursor.description is None:
            raise ValueError("Only SELECT queries that return rows are allowed.")
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(max_rows + 1)
        if len(rows) > max_rows:
            rows = rows[:max_rows]
            columns.append("…")
            rows = [tuple(row) + ("Results truncated to 200 rows",) for row in rows]
        return columns, rows
    finally:
        connection.close()
