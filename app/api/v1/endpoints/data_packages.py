
from fastapi import APIRouter
from app.core.models.DataPackage import DataPackageModel
from app.core.databricks import execute_sql

router = APIRouter()

@router.get('/dataPackages' , response_model=DataPackageModel)
def get_data_packages():
    FETCH_DATA_PACKAGE_QUERY = """ SELECT * FROM data_packages
    """
    print(execute_sql(FETCH_DATA_PACKAGE_QUERY))