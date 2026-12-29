from __future__ import annotations

import re
import sqlite3

# Defense-in-depth deny list. SQLite's authorizer in database.py is the
# final enforcement layer and also blocks writes hidden inside a WITH query.
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|"
    r"PRAGMA|VACUUM|REINDEX|ANALYZE|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE)\b",
    re.IGNORECASE,
)


class SQLValidationError(ValueError):
    pass


def _remove_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    sql = re.sub(r"--[^\r\n]*", " ", sql)
    return sql


def validate_sql(sql: str) -> str:
    """Basic syntactic policy checks before SQLite authorizer enforcement."""
    if not isinstance(sql, str) or not sql.strip():
        raise SQLValidationError("Empty SQL was returned.")

    cleaned = _remove_comments(sql).strip()
    # Permit one optional final semicolon, but no embedded statement separator.
    if ";" in cleaned.rstrip(";"):
        raise SQLValidationError("Multiple SQL statements are not allowed.")
    cleaned = cleaned.rstrip().rstrip(";").strip()

    if not re.match(r"^(SELECT|WITH)\b", cleaned, flags=re.IGNORECASE):
        raise SQLValidationError("Only SELECT or SELECT-based WITH queries are allowed.")

    if _FORBIDDEN.search(cleaned):
        raise SQLValidationError("The query contains a forbidden SQL operation.")

    # Reject common SQLite administrative / metadata access.
    if re.search(r"\bsqlite_(?:master|schema|temp_master|temp_schema)\b",
                 cleaned, flags=re.IGNORECASE):
        raise SQLValidationError("SQLite system tables cannot be queried.")

    return cleaned
