import uvicorn
import asyncio

from fastapi import FastAPI
from app.config import BASE_DIR, setting
from databricks.sdk import WorkspaceClient
from contextlib import asynccontextmanager
from app.queries import DataBricksSQL
from app.db import fetch_records

app = FastAPI(title=setting.APP_NAME)

@app.get('/revenue')
def get_revenue() -> list[dict]:
    connectionSQL = DataBricksSQL()
    return fetch_records(connectionSQL.revenue_metrics_sql)


def main():
    uvicorn.run("app.main:app", reload=True, port=8000)

if __name__ == "__main__":
    main()