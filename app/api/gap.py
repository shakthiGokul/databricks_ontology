"""GET /api/gap: each category, its path to Electronics, and whether the FK query counted it."""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["gap"])


@router.get("/gap")
def get_gap():
    raise HTTPException(status_code=501, detail="Not implemented yet")
