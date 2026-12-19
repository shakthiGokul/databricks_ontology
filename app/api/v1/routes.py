from fastapi import APIRouter

from app.api.v1.endpoints import data_packages

api_router = APIRouter()

api_router.include_router(data_packages.router, tags=["data-packages"])
