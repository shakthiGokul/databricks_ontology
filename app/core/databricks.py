from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementResponse, StatementState

from app.core.config import settings
from app.core.models.DataPackage import ResponseModel


class DataBricksWorkspace:
    def get_workspace_client(self) -> WorkspaceClient:
        return WorkspaceClient(
            host=settings.DATABRICKS_SERVER_HOSTNAME, token=settings.DATABRICKS_TOKEN
        )

    def execute_sql(self, sql: str, schema_name, catalog_name) -> StatementResponse:
        workspace = self.get_workspace_client()
        http_path = settings.DATABRICKS_HTTP_PATH
        if not http_path:
            raise ValueError("DATABRICKS_HTTP_PATH is not set")
        warehouse_id = http_path.split("/")[-1]
        return workspace.statement_execution.execute_statement(
            warehouse_id=warehouse_id,
            catalog=catalog_name,
            schema=schema_name,
            statement=sql,
            wait_timeout="50s",
        )

    def get_rows_columns(
        self,
        sql: str,
        schema_name=settings.DATABRICKS_SCHEMA_NAME,
        catalog_name=settings.DATABRICKS_CATALOG,
    ) -> ResponseModel:
        statement_response = self.execute_sql(sql, schema_name, catalog_name)
        status = statement_response.status.state if statement_response.status is not None else None

        if status != StatementState.SUCCEEDED:
            raise RuntimeError("unable to connect with databricks")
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
        return ResponseModel(columns=column_names, rows=rows)
