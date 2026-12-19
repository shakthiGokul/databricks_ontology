from fastapi import APIRouter

from app.core.databricks import DataBricksWorkspace
from app.core.models.DataPackage import ResponseModel

router = APIRouter()

FETCH_DATA_PACKAGE_QUERY = """ SELECT * FROM data_packages
"""


@router.get("/datapackages", response_model=ResponseModel)
def get_data_packages():
    databricks_workspace = DataBricksWorkspace()
    return databricks_workspace.get_rows_columns(FETCH_DATA_PACKAGE_QUERY)
