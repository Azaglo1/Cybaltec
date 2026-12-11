#!/usr/bin/env python3
"""Initialize the accounting database with schema and seed data."""

import os
import sqlite3

SCHEMA = "schema.sql"
SEED = "seed.sql"
DB = "transactions.db"


def init_db() -> None:
    if os.path.exists(DB):
        print(f"Removing existing database: {DB}")
        os.remove(DB)
    conn = sqlite3.connect(DB)
    with open(SCHEMA, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    with open(SEED, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    print(f"Database initialized: {DB}")


if __name__ == "__main__":
    init_db()
