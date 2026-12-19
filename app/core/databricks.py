from databricks.sdk import WorkspaceClient
from app.core.config import settings

def get_workspace_client() -> WorkspaceClient:
    return WorkspaceClient(host= settings.DATABRICKS_SERVER_HOSTNAME, token = settings.DATABRICKS_TOKEN)

def execute_sql(sql: str, schema_name = settings.DATABRICKS_SCHEMA_NAME, catalog_name = settings.DATABRICKS_CATALOG):
    workspace = get_workspace_client()
    http_path = settings.DATABRICKS_HTTP_PATH
    if not http_path:
        raise ValueError("DATABRICKS_HTTP_PATH is not set")
    warehouseId = http_path.split('/')[-1]
    return workspace.statement_execution.execute_statement(warehouse_id = warehouseId, catalog=catalog_name , schema=schema_name, statement=sql, wait_timeout="50s")