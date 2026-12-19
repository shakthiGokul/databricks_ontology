from databricks.sdk import WorkspaceClient
from config import setting

def get_workspace_client() -> WorkspaceClient:
    return WorkspaceClient(host= setting.DATABRICKS_SERVER_HOSTNAME , token = setting.DATABRICKS_TOKEN)
