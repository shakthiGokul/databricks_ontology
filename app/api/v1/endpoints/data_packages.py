from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_data_package_service
from app.core.schemas.query_result import QueryResult
from app.core.services.data_package_service import DataPackageService

router = APIRouter()


@router.get("/datapackages")
def get_data_packages(
    service: Annotated[DataPackageService, Depends(get_data_package_service)],
) -> QueryResult:
    return service.list_data_packages()
