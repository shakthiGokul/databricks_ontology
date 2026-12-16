"""JSON API endpoints, all served under /api."""

from fastapi import APIRouter

from . import compare, gap, ontology

api_router = APIRouter(prefix="/api")
api_router.include_router(compare.router)
api_router.include_router(gap.router)
api_router.include_router(ontology.router)
