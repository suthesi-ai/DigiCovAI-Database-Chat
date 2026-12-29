from __future__ import annotations

import argparse
from pathlib import Path

from src.chat import run_chat
from src.database import build_database

ROOT = Path(__file__).resolve().parent
SQL_PATH = ROOT / "data" / "shop.sql"
DB_PATH = ROOT / "data" / "shop.db"


def main() -> None:
    parser = argparse.ArgumentParser(description="DigiCovAI - Chat with a Database")
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Create data/shop.db from data/shop.sql (will not overwrite an existing DB)",
    )
    args = parser.parse_args()

    if args.init_db:
        build_database(SQL_PATH, DB_PATH)
        print(f"Database created successfully: {DB_PATH}")
        return

    run_chat(DB_PATH)


if __name__ == "__main__":
    main()
