"""Pydantic models for HTTP request and response bodies."""

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Natural-language question accepted by ``POST /api/query``."""

    question: str = Field(min_length=1)


class QueryResponse(BaseModel):
    """Outcome of SQL generation, execution, and optional self-correction."""

    success: bool
    attempts: int = Field(ge=1)
    sql_executed: str | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, object]] = Field(default_factory=list)
    rowcount: int | None = None
    message: str | None = None
