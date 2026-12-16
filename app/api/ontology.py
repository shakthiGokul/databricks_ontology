"""GET /api/ontology: the raw ontology triples (subject, predicate, object)."""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["ontology"])


@router.get("/ontology")
def get_ontology():
    raise HTTPException(status_code=501, detail="Not implemented yet")
