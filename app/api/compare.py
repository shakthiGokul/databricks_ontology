"""GET /api/compare: FK-only vs ontology revenue for each customer segment."""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["compare"])


@router.get("/compare")
def get_compare():
    raise HTTPException(status_code=501, detail="Not implemented yet")
