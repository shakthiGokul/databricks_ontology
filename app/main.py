import logging

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.routes import api_router
from app.core.config import settings
from app.core.repo.databricks import DatabricksQueryError

logger = logging.getLogger(__name__)

app = FastAPI(title=settings.APP_NAME)

app.include_router(api_router, prefix="/api/v1")


@app.exception_handler(DatabricksQueryError)
async def databricks_query_error_handler(
    request: Request, exc: DatabricksQueryError
) -> JSONResponse:
    logger.error("Databricks query failed on %s: %s", request.url.path, exc)
    return JSONResponse(status_code=502, content={"detail": "Databricks query failed"})


def main():
    uvicorn.run("app.main:app", reload=True, port=8000)


if __name__ == "__main__":
    main()
