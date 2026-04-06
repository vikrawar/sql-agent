"""Groq-backed natural language → SQL with bounded self-correction on execution errors."""

import json
import re
from pathlib import Path

from groq import Groq

from app.config import Settings
from app.database import execute_sql, schema_description_for_prompt
from app.schemas import QueryResponse

# System prompt that strictly constrains output format and SQL dialect.
_SYSTEM_INSTRUCTIONS = (
    "You answer questions about a SQLite database by proposing exactly one SQLite "
    "statement. Respond with ONLY a JSON object, no markdown fences or commentary, "
    'using this shape: {"sql": "<single statement>"}. Use only tables and columns '
    "that appear in the provided schema. Prefer standard SQLite syntax."
)

_Message = dict[str, str]
_SQL_JSON_SHAPE = '{"sql": "..."}'


def _extract_sql_from_model_text(content: str) -> str | None:
    """Parse SQL from model output: JSON first, fenced code block fallback second."""
    text = content.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        obj = None

    if isinstance(obj, dict):
        candidate = obj.get("sql")
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()

    fence = re.search(r"```(?:sql)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence:
        inner = fence.group(1).strip()
        if inner:
            return inner
    return None


def _append_correction_turn(messages: list[_Message], assistant_content: str, prompt: str) -> None:
    """Append assistant output and a corrective user prompt."""
    messages.append({"role": "assistant", "content": assistant_content})
    messages.append({"role": "user", "content": prompt})


def _format_correction_prompt() -> str:
    return (
        f"Reply with ONLY a JSON object of the form {_SQL_JSON_SHAPE} "
        "containing a single SQLite statement. No markdown, no prose."
    )


def _db_error_correction_prompt(sql: str, db_error: str) -> str:
    return (
        "The database rejected the SQL below. Return ONLY "
        f"{_SQL_JSON_SHAPE} with a corrected single SQLite statement.\n\n"
        f"SQL:\n{sql}\n\nError:\n{db_error}"
    )


def _mutation_summary(rowcount: int | None) -> str:
    """Create a user-facing message for non-row-returning statements."""
    if rowcount is None or rowcount < 0:
        return "Statement completed successfully."
    return f"Statement completed ({rowcount} rows affected)."


def _build_success_response(
    *,
    attempts: int,
    sql: str,
    columns: list[str],
    rows: list[dict[str, object]],
    rowcount: int | None,
) -> QueryResponse:
    """Create a consistent success payload for both SELECT and mutation statements."""
    if columns:
        return QueryResponse(
            success=True,
            attempts=attempts,
            sql_executed=sql,
            columns=columns,
            rows=rows,
            rowcount=None,
            message=None,
        )

    return QueryResponse(
        success=True,
        attempts=attempts,
        sql_executed=sql,
        columns=[],
        rows=[],
        rowcount=rowcount,
        message=_mutation_summary(rowcount),
    )


def _build_failure_response(
    *,
    attempts: int,
    last_sql: str | None,
    last_model_text: str | None,
    last_db_error: str | None,
) -> QueryResponse:
    """Create the final failure payload after all retry attempts are consumed."""
    detail = "The model did not return executable SQL in time."
    if last_sql:
        detail = (
            f"Gave up after {attempts} attempts with database errors; "
            "see message for the last driver error."
        )
    elif last_model_text and not last_sql:
        detail = "Model output could not be parsed as JSON with a `sql` field after maximum attempts."

    message = detail
    if last_db_error:
        message = f"{detail} Last database error: {last_db_error}"

    return QueryResponse(
        success=False,
        attempts=attempts,
        sql_executed=last_sql,
        columns=[],
        rows=[],
        rowcount=None,
        message=message,
    )


def run_natural_language_query(
    settings: Settings,
    database_path: Path,
    question: str,
) -> QueryResponse:
    """Generate SQL via Groq, execute it, and retry with error feedback up to three times.

    Performs at most ``sql_max_retries + 1`` executions.
    """
    schema = schema_description_for_prompt(database_path)
    system_message = _SYSTEM_INSTRUCTIONS + "\n\nDatabase schema:\n" + schema
    max_attempts = settings.sql_max_retries + 1

    client = Groq(api_key=settings.groq_api_key)
    messages: list[_Message] = [{"role": "user", "content": question.strip()}]

    last_sql: str | None = None
    last_model_text: str | None = None
    last_db_error: str | None = None

    for attempt_number in range(1, max_attempts + 1):
        completion = client.chat.completions.create(
            model=settings.groq_model,
            messages=[{"role": "system", "content": system_message}, *messages],
            temperature=0.1,
        )
        choice = completion.choices[0].message
        content = (choice.content or "").strip()
        last_model_text = content

        sql = _extract_sql_from_model_text(content)
        if sql is None:
            _append_correction_turn(messages, content, _format_correction_prompt())
            continue

        last_sql = sql
        columns, rows, rowcount, error = execute_sql(database_path, sql)
        if error is None:
            return _build_success_response(
                attempts=attempt_number,
                sql=sql,
                columns=columns,
                rows=rows,
                rowcount=rowcount,
            )

        last_db_error = error
        _append_correction_turn(messages, content, _db_error_correction_prompt(sql, error))

    return _build_failure_response(
        attempts=max_attempts,
        last_sql=last_sql,
        last_model_text=last_model_text,
        last_db_error=last_db_error,
    )
