from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.core.repo.databricks import DatabricksRepository
from app.core.services.data_package_service import DataPackageService


@lru_cache
def get_databricks_repository() -> DatabricksRepository:
    """One repository (and so one Databricks client) shared by every request."""
    return DatabricksRepository()


def get_data_package_service(
    repository: Annotated[DatabricksRepository, Depends(get_databricks_repository)],
) -> DataPackageService:
    return DataPackageService(repository)
