from databricks.sdk import WorkspaceClient 
from databricks.sdk.service.sql import StatementState
from app.core.config import settings

def get_workspace_client() -> WorkspaceClient:
    return WorkspaceClient(host= settings.DATABRICKS_SERVER_HOSTNAME, token = settings.DATABRICKS_TOKEN)

def execute_sql(sql: str, schema_name, catalog_name):
    workspace = get_workspace_client()
    http_path = settings.DATABRICKS_HTTP_PATH
    if not http_path:
        raise ValueError("DATABRICKS_HTTP_PATH is not set")
    warehouseId = http_path.split('/')[-1]
    return workspace.statement_execution.execute_statement(warehouse_id = warehouseId, catalog=catalog_name , schema=schema_name, statement=sql, wait_timeout="50s")

def get_header_body(sql: str, schema_name = settings.DATABRICKS_SCHEMA_NAME, catalog_name = settings.DATABRICKS_CATALOG):
    statementResponse = execute_sql(sql , schema_name, catalog_name)
    status = statementResponse.status.state if statementResponse.status is not None else None
    
    if status != StatementState.SUCCEEDED:
        raise RuntimeError('unable to connect with databricks')
    manifest = statementResponse.manifest
    result = statementResponse.result
    columns = manifest.schema.columns if manifest and manifest.schema and manifest.schema.columns else []
    newRows = result.data_array if result and result.data_array else []
    newColumns = []
    for col in columns:
        newColumns.append(col.name)
    dataModel = {
        "columns": newColumns,
        "rows": newRows
    }
    return dataModel