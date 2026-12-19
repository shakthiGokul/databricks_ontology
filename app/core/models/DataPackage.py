from pydantic import BaseModel


class QueryDataPackageModel(BaseModel):
    columns: list[str]
    rows: list[list[str | None]]
