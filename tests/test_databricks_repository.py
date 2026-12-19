import pytest
from databricks.sdk.service.sql import (
    ColumnInfo,
    ResultData,
    ResultManifest,
    ResultSchema,
    ServiceError,
    StatementResponse,
    StatementState,
    StatementStatus,
)

from app.core.repo.databricks import DatabricksQueryError, DatabricksRepository


def _repository_returning(
    response: StatementResponse, monkeypatch: pytest.MonkeyPatch
) -> DatabricksRepository:
    repository = DatabricksRepository()
    monkeypatch.setattr(repository, "execute_sql", lambda *_args, **_kwargs: response)
    return repository


def test_get_rows_columns_maps_columns_and_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    response = StatementResponse(
        status=StatementStatus(state=StatementState.SUCCEEDED),
        manifest=ResultManifest(
            schema=ResultSchema(columns=[ColumnInfo(name="id"), ColumnInfo(name="name")])
        ),
        result=ResultData(data_array=[["1", "Gold"], ["2", None]]),
    )
    repository = _repository_returning(response, monkeypatch)

    result = repository.get_rows_columns("SELECT id, name FROM data_packages")

    assert result.columns == ["id", "name"]
    assert result.rows == [["1", "Gold"], ["2", None]]


def test_get_rows_columns_returns_empty_result_when_no_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = StatementResponse(
        status=StatementStatus(state=StatementState.SUCCEEDED),
        manifest=ResultManifest(schema=ResultSchema(columns=[ColumnInfo(name="id")])),
        result=None,
    )
    repository = _repository_returning(response, monkeypatch)

    result = repository.get_rows_columns("SELECT id FROM data_packages")

    assert result.columns == ["id"]
    assert result.rows == []


def test_get_rows_columns_raises_when_statement_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    response = StatementResponse(
        status=StatementStatus(
            state=StatementState.FAILED,
            error=ServiceError(message="TABLE_OR_VIEW_NOT_FOUND"),
        )
    )
    repository = _repository_returning(response, monkeypatch)

    with pytest.raises(DatabricksQueryError, match="TABLE_OR_VIEW_NOT_FOUND"):
        repository.get_rows_columns("SELECT * FROM missing_table")
