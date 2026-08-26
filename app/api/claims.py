"""Claim endpoints, including retrieval of claims by work."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api import serializers
from app.api.deps import Pagination, pagination_params
from app.database import get_db
from app.schemas.claim import ClaimCreate, ClaimOut
from app.schemas.common import Page, PageMeta
from app.services import claim_service

router = APIRouter(tags=["claims"])


@router.post("/claims", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
def create_claim(payload: ClaimCreate, db: Session = Depends(get_db)) -> ClaimOut:
    """Create a claim, storing the submitter's exact original text verbatim."""
    claim = claim_service.create_claim(db, payload)
    return serializers.claim_out(db, claim)


@router.get("/claims/{claim_id}", response_model=ClaimOut)
def get_claim(claim_id: int, db: Session = Depends(get_db)) -> ClaimOut:
    return serializers.claim_out(db, claim_service.get_claim(db, claim_id))


@router.get("/works/{work_id}/claims", response_model=Page[ClaimOut])
def list_claims_by_work(
    work_id: int,
    page: Pagination = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> Page[ClaimOut]:
    """List a work's claims in the fixed order:

    normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC.
    """
    rows, total = claim_service.list_claims_by_work(db, work_id, page.limit, page.offset)
    return Page[ClaimOut](
        items=[serializers.claim_out(db, c) for c in rows],
        page=PageMeta(total=total, limit=page.limit, offset=page.offset, count=len(rows)),
    )
