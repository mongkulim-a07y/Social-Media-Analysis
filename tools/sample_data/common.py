"""Shared helpers for the scripts that made part of the sample data in sql/1_DDL.sql.

They were used once, to write sql/5_Future_Work.sql. That file is now part of files 1-3,
so these scripts only show how the data was made. They cannot run any more.
"""
import argparse
from pathlib import Path

import mysql.connector

SQL_FILE = Path(__file__).parent.parent.parent / "sql" / "5_Future_Work.sql"


def read_options():
    """Options typed after the script name. --gemini is only used by label_sentiment.py."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=3306, help="MySQL port")
    parser.add_argument("--gemini", action="store_true", help="label with Gemini (label_sentiment.py)")
    return parser.parse_args()


def connect():
    """Log in with the read-only account. These scripts never change the database.

    Use a FRESH database, not the one you work with, so the sample data is always the same.
    """
    return mysql.connector.connect(host="127.0.0.1", port=read_options().port, database="social_media",
                                   user="viewer", password="viewer123")


def write_data(name, table, columns, rows):
    """Replace the rows between the BEGIN DATA and END DATA lines of one block in the SQL file."""
    begin, end = f"-- BEGIN DATA {name}\n", f"-- END DATA {name}\n"
    parts = []
    for i in range(0, len(rows), 1000):   # 1000 rows in each INSERT
        values = ",\n".join("(" + ", ".join(to_sql(v) for v in row) + ")" for row in rows[i:i + 1000])
        parts.append(f"INSERT IGNORE INTO {table} ({', '.join(columns)}) VALUES\n{values};\n")
    text = SQL_FILE.read_text(encoding="utf-8")
    before, rest = text.split(begin)
    after = rest.split(end)[1]
    SQL_FILE.write_text(before + begin + "\n".join(parts) + end + after, encoding="utf-8", newline="\n")
    print(f"{name}: {len(rows)} rows written to {SQL_FILE.name}")


def to_sql(value):
    if value is None:
        return "NULL"
    if isinstance(value, int):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"
