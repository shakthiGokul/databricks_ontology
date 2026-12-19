
from fastapi import APIRouter
from app.core.models.DataPackage import QueryDataPackageModel
from app.core.databricks import get_header_body

router = APIRouter()

@router.get('/datapackages' , response_model=QueryDataPackageModel)
def get_data_packages():
    FETCH_DATA_PACKAGE_QUERY = """ SELECT * FROM data_packages
    """
    return get_header_body(FETCH_DATA_PACKAGE_QUERY)
    