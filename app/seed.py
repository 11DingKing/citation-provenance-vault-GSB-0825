import json
from pathlib import Path

from sqlalchemy.orm import Session

from app import models
from app.hashing import sha256_hex
from app.models import EvidenceStatus, Verdict
from app.normalize import normalize_title

FIXTURE_PATH = (
    Path(__file__).resolve().parent.parent
    / "fixtures"
    / "synthetic_hongloumeng_ch77.json"
)


def seed_synthetic(db: Session, path: Path | None = None) -> dict:
    data = json.loads((path or FIXTURE_PATH).read_text(encoding="utf-8"))
    if not data.get("synthetic"):
        raise ValueError("拒绝加载未声明 synthetic=true 的夹具文件")

    title = data["work"]["title"]
    existing_work = db.query(models.Work).filter_by(title=title).one_or_none()
    if existing_work is not None:
        return {
            "status": "already_seeded",
            "workId": existing_work.id,
            "notice": data.get("notice"),
        }

    work = models.Work(title=title, normalized_title=normalize_title(title))
    db.add(work)
    db.flush()

    edition_data = data["edition"]
    edition = models.Edition(
        work_id=work.id,
        edition_label=edition_data["edition_label"],
        edition_year=edition_data.get("edition_year"),
    )
    db.add(edition)
    db.flush()

    blocks: dict[tuple[str, int], models.SourceBlock] = {}
    for block_data in data["blocks"]:
        block = models.SourceBlock(
            edition_id=edition.id,
            page_label=block_data["page_label"],
            block_seq=block_data["block_seq"],
            text=block_data["text"],
            sha256=sha256_hex(block_data["text"]),
        )
        db.add(block)
        db.flush()
        blocks[(block_data["page_label"], block_data["block_seq"])] = block

    claim_summaries = []
    for claim_data in data["claims"]:
        claim = models.Claim(
            work_id=work.id,
            submitter=claim_data["submitter"],
            quote_text=claim_data["quote_text"],
        )
        db.add(claim)
        db.flush()

        for evidence in claim_data.get("evidence", []):
            key = (evidence["page_label"], evidence["block_seq"])
            block = blocks.get(key)
            if block is None:
                raise ValueError(f"夹具引用了不存在的块: {key}")
            snippet = evidence["snippet"]
            start = block.text.find(snippet)
            if start < 0:
                raise ValueError(f"片段在块文本中不存在: {snippet}")
            link = models.EvidenceLink(
                claim_id=claim.id,
                edition_id=edition.id,
                source_block_id=block.id,
                page_label=block.page_label,
                block_seq=block.block_seq,
                char_start=start,
                char_end=start + len(snippet),
                source_sha256=block.sha256,
                status=EvidenceStatus.ACTIVE,
            )
            db.add(link)

        review_seq = 0
        if "review" in claim_data:
            review_data = claim_data["review"]
            review_seq = 1
            db.add(
                models.ReviewDecision(
                    claim_id=claim.id,
                    seq=1,
                    verdict=Verdict(review_data["verdict"]),
                    reviewer=review_data["reviewer"],
                    rationale=review_data.get("rationale"),
                    idempotency_key=review_data["idempotency_key"],
                )
            )

        db.flush()
        claim_summaries.append(
            {
                "claimId": claim.id,
                "quoteText": claim.quote_text,
                "reviewSeq": review_seq,
            }
        )

    db.commit()
    return {
        "status": "seeded",
        "workId": work.id,
        "editionId": edition.id,
        "claims": claim_summaries,
        "notice": data.get("notice"),
    }
