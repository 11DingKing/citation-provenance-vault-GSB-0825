"""Synthetic fixtures referencing *Dream of the Red Chamber* chapter 77.

IMPORTANT: This is SYNTHETIC TEST DATA.
- The edition label, year, page numbers, and block sequences are invented placeholders.
- The source-block text is NOT quoted from any real edition and is explicitly marked
  as synthetic; it must never be presented as an actual original text.
- No real bibliographic metadata is asserted. The vault stores only what a human
  submits; these seed values exist solely to exercise the code paths.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.models import Claim, Edition, EvidenceLink, SourceBlock, Work
from app.models.enums import EvidenceStatus
from app.services.hashing import sha256_text

SYNTHETIC_WORK_TITLE = "红楼梦（合成测试用例·非真实书目）"
SYNTHETIC_EDITION_LABEL = "SYNTHETIC-EDITION-FOR-TESTS-NO-REAL-METADATA"
SYNTHETIC_NOTE = (
    "SYNTHETIC FIXTURE: page numbers and text are fabricated placeholders for "
    "automated tests only. Do not treat as real source material or bibliographic data."
)


@dataclass
class SeededBlock:
    page_number: int
    block_seq: int
    text: str


@dataclass
class SeededClaim:
    submitter_statement: str
    claimant: str
    evidence: list[tuple[int, int, int, int]] = field(default_factory=list)


BLOCKS: list[SeededBlock] = [
    SeededBlock(
        page_number=1,
        block_seq=1,
        text=(
            "[合成测试文本·非任何版本原文] "
            "第七十七回 俏丫鬟抱屈夭风流 美优伶斩情归水月。"
            " 本段用于校验字符区间与哈希追踪，不得作为引文依据。"
        ),
    ),
    SeededBlock(
        page_number=1,
        block_seq=2,
        text=(
            "[合成测试文本·非任何版本原文] "
            " synthetic placeholder: a character is dismissed from the household. "
            "用于测试证据状态在源文本修订后的失效逻辑。"
        ),
    ),
    SeededBlock(
        page_number=2,
        block_seq=1,
        text=(
            "[合成测试文本·非任何版本原文] "
            "synthetic placeholder for a second page; no real pagination is implied."
        ),
    ),
]


CLAIMS: list[SeededClaim] = [
    SeededClaim(
        submitter_statement="提交者原句：第七十七回写到晴雯被撵出大观园。（这是待核验主张，非系统生成）",
        claimant="tester-alice",
        evidence=[(1, 1, 0, 30)],
    ),
    SeededClaim(
        submitter_statement="提交者原句：本回有丫鬟含屈而亡的情节。（这是待核验主张，非系统生成）",
        claimant="tester-bob",
        evidence=[(1, 1, 10, 40)],
    ),
    SeededClaim(
        submitter_statement="提交者原句：第二页是合成占位内容。（这是待核验主张，非系统生成）",
        claimant="tester-alice",
        evidence=[(2, 1, 0, 20)],
    ),
]


@dataclass
class SeededDataset:
    work_id: uuid.UUID
    edition_id: uuid.UUID
    block_ids: dict[tuple[int, int], uuid.UUID]
    claim_ids: list[uuid.UUID]


def seed_dream_of_red_chamber(db: Session) -> SeededDataset:
    work = Work(
        id=uuid.uuid4(),
        normalized_title="红楼梦（合成测试用例·非真实书目）",
        display_title=SYNTHETIC_WORK_TITLE,
        author_display=None,
        note=SYNTHETIC_NOTE,
    )
    db.add(work)
    db.flush()

    edition = Edition(
        id=uuid.uuid4(),
        work_id=work.id,
        edition_year=None,
        edition_label=SYNTHETIC_EDITION_LABEL,
        note=SYNTHETIC_NOTE,
    )
    db.add(edition)
    db.flush()

    block_ids: dict[tuple[int, int], uuid.UUID] = {}
    for seeded in BLOCKS:
        block = SourceBlock(
            id=uuid.uuid4(),
            edition_id=edition.id,
            page_number=seeded.page_number,
            block_seq=seeded.block_seq,
            text=seeded.text,
            sha256=sha256_text(seeded.text),
        )
        db.add(block)
        db.flush()
        block_ids[(seeded.page_number, seeded.block_seq)] = block.id

    claim_ids: list[uuid.UUID] = []
    for seeded in CLAIMS:
        claim = Claim(
            id=uuid.uuid4(),
            work_id=work.id,
            submitter_statement=seeded.submitter_statement,
            claimant=seeded.claimant,
            current_review_seq=0,
            current_conclusion=None,
        )
        db.add(claim)
        db.flush()
        for page_number, block_seq, char_start, char_end in seeded.evidence:
            block_id = block_ids[(page_number, block_seq)]
            block = db.get(SourceBlock, block_id)
            assert block is not None
            link = EvidenceLink(
                id=uuid.uuid4(),
                claim_id=claim.id,
                edition_id=edition.id,
                page_number=page_number,
                block_seq=block_seq,
                char_start=char_start,
                char_end=char_end,
                source_sha256_at_submission=block.sha256,
                status=EvidenceStatus.ACTIVE,
            )
            db.add(link)
        db.flush()
        claim_ids.append(claim.id)

    db.commit()
    return SeededDataset(
        work_id=work.id,
        edition_id=edition.id,
        block_ids=block_ids,
        claim_ids=claim_ids,
    )
