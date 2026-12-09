import sqlite3
from .config import DB_PATH


def get_connection():
    conn = sqlite3.connect(
        f"{DB_PATH.as_uri()}?mode=ro",
        uri=True,
        timeout=3
    )

    conn.execute("PRAGMA query_only = ON")

    return conn
