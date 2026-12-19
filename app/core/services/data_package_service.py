from app.core.repo.databricks import DatabricksRepository
from app.core.schemas.query_result import QueryResult

LIST_DATA_PACKAGES_QUERY = "SELECT * FROM data_packages"


class DataPackageService:
    def __init__(self, repository: DatabricksRepository) -> None:
        self._repository = repository

    def list_data_packages(self) -> QueryResult:
        return self._repository.get_rows_columns(LIST_DATA_PACKAGES_QUERY)
