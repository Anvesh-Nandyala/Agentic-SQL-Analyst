import sqlite3
import time
import logging
import hashlib
import sqlglot

from contextlib import closing
from langchain_core.tools import tool

from .config import (
    ALLOWED_TABLES,
    BLOCKED_COLUMNS,
    MAX_ROWS,
    QUERY_TIMEOUT
)

from .connection import get_connection
from .guardrails import validate_sql, sql_authorizer

logger = logging.getLogger(__name__)


@tool
def list_tables() -> list[str]:
    """List all database tables that the agent is authorized to access."""

    return sorted(ALLOWED_TABLES)


@tool
def get_schema(table_name: str) -> dict:
    """Return the columns, data types and foreign keys of an authorized table."""

    if table_name not in ALLOWED_TABLES:
        return {"error": "Unauthorized table"}

    with closing(get_connection()) as conn:
        columns = conn.execute(
            f'PRAGMA table_info("{table_name}")'
        ).fetchall()

        foreign_keys = conn.execute(
            f'PRAGMA foreign_key_list("{table_name}")'
        ).fetchall()

    return {
        "table": table_name,
        "columns": [
            {
                "name": row[1],
                "type": row[2],
                "primary_key": bool(row[5])
            }
            for row in columns
            if (table_name.lower(), row[1].lower())
            not in BLOCKED_COLUMNS
        ],
        "foreign_keys": [
            {
                "references_table": row[2],
                "from_column": row[3],
                "to_column": row[4]
            }
            for row in foreign_keys
            if row[2] in ALLOWED_TABLES
        ]
    }


def get_secure_connection():

    conn = get_connection()

    conn.set_authorizer(sql_authorizer)

    conn.setlimit(
        sqlite3.SQLITE_LIMIT_LENGTH,
        65536
    )

    deadline = time.monotonic() + QUERY_TIMEOUT

    conn.set_progress_handler(
        lambda: int(time.monotonic() > deadline),
        1000
    )

    return conn


@tool
def check_sql(query: str) -> dict:
    """Validate SQL syntax, permissions and database compatibility without returning data."""

    try:
        query = validate_sql(query)

        with closing(get_secure_connection()) as conn:
            conn.execute("EXPLAIN QUERY PLAN " + query).fetchall()

        return {
            "valid": True,
            "query": query
        }

    except (ValueError, sqlite3.Error, sqlglot.errors.SqlglotError) as e:
        return {
            "valid": False,
            "error": str(e)
        }


@tool
def execute_sql(query: str) -> dict:
    """Execute a single authorized read-only SQL query and return at most 50 rows."""

    started = time.monotonic()

    try:
        query = validate_sql(query)

        query_id = hashlib.sha256(
            query.encode()
        ).hexdigest()[:12]

        logger.info("Executing SQL: %s", query_id)

        with closing(get_secure_connection()) as conn:

            cursor = conn.execute(query)

            columns = [
                column[0]
                for column in cursor.description
            ]

            rows = cursor.fetchmany(MAX_ROWS + 1)

        truncated = len(rows) > MAX_ROWS

        rows = rows[:MAX_ROWS]

        elapsed = round(
            time.monotonic() - started, 4
        )

        logger.info(
            "SQL completed: %s rows=%d time=%s",
            query_id,
            len(rows),
            elapsed
        )

        return {
            "status": "success",
            "query": query,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "truncated": truncated,
            "execution_time": elapsed
        }

    except (ValueError, sqlite3.Error, sqlglot.errors.SqlglotError) as e:

        return {
            "status": "error",
            "error": str(e)
        }
