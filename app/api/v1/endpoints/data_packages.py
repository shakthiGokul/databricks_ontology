from fastapi import APIRouter

from app.core.databricks import get_header_body
from app.core.models.DataPackage import QueryDataPackageModel

router = APIRouter()

FETCH_DATA_PACKAGE_QUERY = """ SELECT * FROM data_packages
"""


@router.get("/datapackages", response_model=QueryDataPackageModel)
def get_data_packages():
    return get_header_body(FETCH_DATA_PACKAGE_QUERY)
