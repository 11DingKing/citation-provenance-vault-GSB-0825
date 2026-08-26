import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import pagination_params
from app.api.serializers import serialize_claim, serialize_claim_summary
from app.database import get_db
from app.errors import NotFoundError
from app.schemas import (
    ClaimCreate,
    ClaimRead,
    ClaimSummary,
    EvidenceLinkCreate,
    EvidenceLinkRead,
    Page,
)
from app.api.serializers import serialize_evidence_link
from app.services import claim_service

router = APIRouter(tags=["claims"])


@router.post("/claims", response_model=ClaimRead, status_code=status.HTTP_201_CREATED)
def create_claim(data: ClaimCreate, db: Session = Depends(get_db)) -> ClaimRead:
    claim = claim_service.create_claim(db, data)
    db.commit()
    db.refresh(claim)
    return serialize_claim(db, claim)


@router.get("/claims/{claim_id}", response_model=ClaimRead)
def get_claim(claim_id: uuid.UUID, db: Session = Depends(get_db)) -> ClaimRead:
    claim = claim_service.get_claim(db, claim_id)
    if claim is None:
        raise NotFoundError("Claim", claim_id)
    return serialize_claim(db, claim)


@router.post(
    "/claims/{claim_id}/evidence-links",
    response_model=EvidenceLinkRead,
    status_code=status.HTTP_201_CREATED,
)
def add_evidence_link(
    claim_id: uuid.UUID,
    data: EvidenceLinkCreate,
    db: Session = Depends(get_db),
) -> EvidenceLinkRead:
    ev = claim_service.add_evidence_link(db, claim_id, data)
    db.commit()
    db.refresh(ev)
    return serialize_evidence_link(db, ev)


@router.get("/works/{work_id}/claims", response_model=Page[ClaimSummary])
def list_claims_for_work(
    work_id: uuid.UUID,
    pagination: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> Page[ClaimSummary]:
    limit, offset = pagination
    claims, total = claim_service.list_claims_for_work(db, work_id, limit, offset)
    return Page[ClaimSummary](
        items=[serialize_claim_summary(c) for c in claims],
        total=total,
        limit=limit,
        offset=offset,
    )
