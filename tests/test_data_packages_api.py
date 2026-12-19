from fastapi.testclient import TestClient

from app.api.deps import get_data_package_service
from app.core.repo.databricks import DatabricksQueryError
from app.core.schemas.query_result import QueryResult
from app.main import app


class FakeDataPackageService:
    def __init__(self, result: QueryResult | None = None, error: Exception | None = None):
        self._result = result
        self._error = error

    def list_data_packages(self) -> QueryResult:
        if self._error:
            raise self._error
        assert self._result is not None
        return self._result


def test_get_data_packages_returns_columns_and_rows(client: TestClient) -> None:
    result = QueryResult(columns=["id", "name"], rows=[["1", "Gold"], ["2", None]])
    app.dependency_overrides[get_data_package_service] = lambda: FakeDataPackageService(result)

    response = client.get("/api/v1/datapackages")

    assert response.status_code == 200
    assert response.json() == {"columns": ["id", "name"], "rows": [["1", "Gold"], ["2", None]]}


def test_get_data_packages_returns_502_when_databricks_fails(client: TestClient) -> None:
    error = DatabricksQueryError("Statement finished in state FAILED: table not found")
    app.dependency_overrides[get_data_package_service] = lambda: FakeDataPackageService(error=error)

    response = client.get("/api/v1/datapackages")

    assert response.status_code == 502
    assert response.json() == {"detail": "Databricks query failed"}
