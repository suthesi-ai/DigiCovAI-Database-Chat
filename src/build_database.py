from pathlib import Path
import sqlite3

PROJECT_DIR = Path(__file__).resolve().parent.parent
SQL_FILE = PROJECT_DIR / "data" / "shop.sql"
DB_FILE = PROJECT_DIR / "shop.db"

if not SQL_FILE.exists():
    raise FileNotFoundError(f"SQL file not found: {SQL_FILE}")

if DB_FILE.exists():
    raise FileExistsError(
        f"{DB_FILE} already exists. Not overwriting it."
    )

connection = sqlite3.connect(DB_FILE)

try:
    connection.executescript(SQL_FILE.read_text(encoding="utf-8"))
    connection.commit()

    tables = connection.execute(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' ORDER BY name"
    ).fetchall()

    print("Database created successfully!")
    print("\nTables:")
    for (table_name,) in tables:
        count = connection.execute(
            f'SELECT COUNT(*) FROM "{table_name}"'
        ).fetchone()[0]
        print(f"{table_name}: {count} rows")

finally:
    connection.close()
