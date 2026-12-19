from pydantic import BaseModel


class ResponseModel(BaseModel):
    columns: list[str]
    rows: list[list[str | None]]
