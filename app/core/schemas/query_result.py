from pydantic import BaseModel


class QueryResult(BaseModel):
    """Tabular result of a SQL statement: column names plus rows of string values."""

    columns: list[str]
    rows: list[list[str | None]]
