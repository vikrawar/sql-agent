"""SQLite helpers for bootstrap, schema introspection, and statement execution."""

import sqlite3
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from app.config import Settings, repo_root

QueryExecutionResult = tuple[list[str], list[dict[str, object]], int | None, str | None]


def get_database_path(settings: Settings) -> Path:
    """Resolve and return the sqlite file path from settings."""
    return settings.resolved_database_path()


def _count_user_tables(connection: sqlite3.Connection) -> int:
    """Return number of non-system tables in the current database."""
    row = connection.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchone()
    return int(row[0]) if row else 0


def _load_seed_script(seed_sql_path: Path) -> str:
    """Read bundled schema + seed SQL from disk."""
    return seed_sql_path.read_text(encoding="utf-8")


def ensure_bootstrap(database_path: Path, seed_sql_path: Path) -> None:
    """Create DB file and run bundled schema/seed script on first startup."""
    database_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(str(database_path)) as connection:
        if _count_user_tables(connection) > 0:
            return

        seed_script = _load_seed_script(seed_sql_path)
        connection.executescript(seed_script)
        connection.commit()


def _format_column_description(column_info: tuple[object, ...]) -> str:
    """Format one PRAGMA table_info row as a compact prompt line."""
    # PRAGMA table_info columns: cid, name, type, notnull, dflt_value, pk
    _, col_name, col_type, not_null, _, primary_key = column_info

    flags: list[str] = []
    if not_null:
        flags.append("NOT NULL")
    if primary_key:
        flags.append("PRIMARY KEY")

    suffix = f" ({', '.join(flags)})" if flags else ""
    return f"  - {col_name} {col_type}{suffix}"


def _build_schema_block(
    connection: sqlite3.Connection,
    table_name: str,
    create_sql: str | None,
) -> str:
    """Build one table block used in schema prompt text."""
    pragma_rows = connection.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    column_lines = [_format_column_description(row) for row in pragma_rows]
    schema_lines = [f"-- {table_name} columns", *column_lines]
    if not create_sql:
        return "\n".join(schema_lines)

    create_stmt = create_sql.strip().rstrip(";") + ";"
    return f"{create_stmt}\n" + "\n".join(schema_lines)


def schema_description_for_prompt(database_path: Path) -> str:
    """Build compact table/column text used in the LLM system prompt."""
    with sqlite3.connect(str(database_path)) as connection:
        tables = connection.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()

        blocks = [_build_schema_block(connection, table_name, create_sql) for table_name, create_sql in tables]
        return "\n\n".join(blocks)


def _json_safe_value(value: object) -> object:
    """Convert driver values to JSON-serializable Python built-ins."""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _json_safe_row(row: dict[str, object]) -> dict[str, object]:
    return {key: _json_safe_value(val) for key, val in row.items()}


def _extract_select_result(cursor: sqlite3.Cursor) -> QueryExecutionResult:
    """Convert row-returning cursor data into API response shape."""
    columns = [column[0] for column in cursor.description or []]
    rows = [_json_safe_row(dict(row)) for row in cursor.fetchall()]
    return columns, rows, None, None


def _extract_mutation_result(cursor: sqlite3.Cursor) -> QueryExecutionResult:
    """Convert non-row statement outcome into API response shape."""
    return [], [], cursor.rowcount, None


def execute_sql(
    database_path: Path,
    sql: str,
) -> QueryExecutionResult:
    """Execute a single SQL statement and return rows or rowcount.

    Returns ``(columns, rows, rowcount, error)``. On success ``error`` is
    ``None``; for result sets ``rowcount`` is ``None``, for mutations
    ``columns``/``rows`` are empty and ``rowcount`` may be an integer.
    """
    try:
        with sqlite3.connect(str(database_path), detect_types=sqlite3.PARSE_DECLTYPES) as connection:
            connection.row_factory = sqlite3.Row
            cursor = connection.execute(sql)

            if cursor.description:
                return _extract_select_result(cursor)

            connection.commit()
            return _extract_mutation_result(cursor)
    except sqlite3.Error as exc:
        return [], [], None, str(exc)


def bundled_seed_path() -> Path:
    """Default path to ``data/schema_and_seed.sql`` under the repository root."""
    return repo_root() / "data" / "schema_and_seed.sql"
