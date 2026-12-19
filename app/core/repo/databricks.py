from functools import cached_property

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementResponse, StatementState

from app.core.config import settings
from app.core.schemas.query_result import QueryResult


class DatabricksQueryError(RuntimeError):
    """Raised when a SQL statement does not finish successfully on Databricks."""


class DatabricksRepository:
    """Runs SQL on the Databricks SQL warehouse configured in settings."""

    @cached_property
    def client(self) -> WorkspaceClient:
        return WorkspaceClient(
            host=settings.DATABRICKS_SERVER_HOSTNAME, token=settings.DATABRICKS_TOKEN
        )

    def execute_sql(
        self,
        sql: str,
        schema_name: str | None = None,
        catalog_name: str | None = None,
    ) -> StatementResponse:
        http_path = settings.DATABRICKS_HTTP_PATH
        if not http_path:
            raise ValueError("DATABRICKS_HTTP_PATH is not set")
        warehouse_id = http_path.split("/")[-1]
        return self.client.statement_execution.execute_statement(
            warehouse_id=warehouse_id,
            catalog=catalog_name or settings.DATABRICKS_CATALOG,
            schema=schema_name or settings.DATABRICKS_SCHEMA_NAME,
            statement=sql,
            wait_timeout="50s",
        )

    def get_rows_columns(
        self,
        sql: str,
        schema_name: str | None = None,
        catalog_name: str | None = None,
    ) -> QueryResult:
        statement_response = self.execute_sql(sql, schema_name, catalog_name)
        status = statement_response.status
        state = status.state if status else None

        if state != StatementState.SUCCEEDED:
            error = status.error if status else None
            message = error.message if error and error.message else "no error details"
            raise DatabricksQueryError(f"Statement finished in state {state}: {message}")

        manifest = statement_response.manifest
        result = statement_response.result
        columns = (
            manifest.schema.columns
            if manifest and manifest.schema and manifest.schema.columns
            else []
        )
        data_array = result.data_array if result and result.data_array else []
        rows: list[list[str | None]] = [list(row) for row in data_array]
        column_names = [col.name or "" for col in columns]
        return QueryResult(columns=column_names, rows=rows)
