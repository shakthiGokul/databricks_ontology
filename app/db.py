"""Databricks SQL connection, configured from .env."""
from typing import Any

from databricks import sql

from app.config import setting


def get_connection():
    hostname = (setting.DATABRICKS_SERVER_HOSTNAME or "").removeprefix("https://").rstrip("/")
    return sql.connect(
        server_hostname=hostname,
        http_path=setting.DATABRICKS_HTTP_PATH,
        access_token=setting.DATABRICKS_TOKEN,
    )


def fetch_records(query: str) -> list[dict[str, Any]]:
    """Run a query and return each row as a dict keyed by column name."""
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute(query)
        if cursor.description is None:  # statement returned no result set
            return []
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
