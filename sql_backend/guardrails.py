import sqlite3
import sqlglot

from sqlglot import exp

from .config import (
    ALLOWED_TABLES,
    BLOCKED_COLUMNS,
    ALLOWED_FUNCTIONS
)


def validate_sql(query: str) -> str:

    if not query.strip():
        raise ValueError("Empty SQL query")

    if len(query) > 10000:
        raise ValueError("Query exceeds maximum length")

    statements = sqlglot.parse(
        query,
        read="sqlite"
    )

    if len(statements) != 1:
        raise ValueError("Only one SQL statement is allowed")

    statement = statements[0]

    if not isinstance(statement, exp.Select):
        raise ValueError("Only SELECT queries are allowed")

    forbidden = (
        exp.Insert,
        exp.Update,
        exp.Delete,
        exp.Drop,
        exp.Create,
        exp.Alter,
        exp.Command
    )

    for node in statement.walk():
        if isinstance(node, forbidden):
            raise ValueError("Forbidden SQL operation")

    return statement.sql(dialect="sqlite")


def sql_authorizer(action, arg1, arg2, db_name, source):

    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK

    if action == sqlite3.SQLITE_READ:

        allowed = {
            table.lower() for table in ALLOWED_TABLES
        }

        table = (arg1 or "").lower()
        column = (arg2 or "").lower()

        if db_name != "main":
            return sqlite3.SQLITE_DENY

        if table not in allowed:
            return sqlite3.SQLITE_DENY

        if (table, column) in BLOCKED_COLUMNS:
            return sqlite3.SQLITE_DENY

        return sqlite3.SQLITE_OK

    if action == sqlite3.SQLITE_FUNCTION:

        if (arg2 or "").lower() in ALLOWED_FUNCTIONS:
            return sqlite3.SQLITE_OK

    return sqlite3.SQLITE_DENY
