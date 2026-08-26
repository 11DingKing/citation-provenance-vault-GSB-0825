"""Synthetic test fixture: *Dream of the Red Chamber* (红楼梦), chapter 77.

IMPORTANT -- THIS IS SYNTHETIC DATA.

The text blocks below are short, original, paraphrase-style sentences written
purely for testing. They are NOT the actual wording of 曹雪芹's novel, and the
page markers are deliberately fake ("synthetic-p077-a" etc.), NOT real
bibliographic page numbers of any printed edition. The edition label, publisher,
and year are invented placeholders. Nothing here should be treated as a citation
of a real source. See README.md ("Synthetic fixtures vs. real material").

The fixture seeds one work, one synthetic edition, and a few source blocks with
their canonical hashes, so tests can exercise hashing/staleness, concurrent
review, and stable pagination without touching the network.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Edition, SourceBlock, Work
from app.services.hashing import normalize_title, sha256_text

# Synthetic, original paraphrase lines standing in for chapter 77's content.
# Kept intentionally generic so they can never be mistaken for the real text.
SYNTHETIC_BLOCKS: list[tuple[str, int, str]] = [
    (
        "synthetic-p077-a",
        0,
        "【合成文本·非原文】第七十七回：园中众人因故离散，管事者清点房中什物，"
        "气氛低回，仅作测试之用。",
    ),
    (
        "synthetic-p077-a",
        1,
        "【合成文本·非原文】一名侍女被遣离去，众姊妹私下叹惋，此句为占位描述，"
        "并非任何版本之真实字句。",
    ),
    (
        "synthetic-p077-b",
        0,
        "【合成文本·非原文】夜色渐深，灯下低语数句，用以验证字符区间与哈希，"
        "不得据此引用真实页码。",
    ),
]

WORK_TITLE = "红楼梦"
WORK_AUTHOR = "曹雪芹 (synthetic attribution placeholder)"
EDITION_LABEL = "Synthetic Test Edition (not a real edition)"
EDITION_PUBLISHER = "Synthetic Fixtures Press (fictional)"
EDITION_YEAR = 1791  # placeholder year for NULLS-LAST ordering tests only


@dataclass
class SeededFixture:
    work: Work
    edition: Edition
    blocks: list[SourceBlock]


def seed_dream_of_red_chamber(db: Session) -> SeededFixture:
    """Insert the synthetic 红楼梦 ch.77 fixture and return the created rows."""
    work = Work(
        title=WORK_TITLE,
        normalized_title=normalize_title(WORK_TITLE),
        author=WORK_AUTHOR,
    )
    db.add(work)
    db.flush()

    edition = Edition(
        work_id=work.id,
        label=EDITION_LABEL,
        publisher=EDITION_PUBLISHER,
        year=EDITION_YEAR,
    )
    db.add(edition)
    db.flush()

    blocks: list[SourceBlock] = []
    for page_label, block_index, text in SYNTHETIC_BLOCKS:
        block = SourceBlock(
            edition_id=edition.id,
            page_label=page_label,
            block_index=block_index,
            text=text,
            content_sha256=sha256_text(text),
        )
        db.add(block)
        blocks.append(block)

    db.commit()
    for row in (work, edition, *blocks):
        db.refresh(row)
    return SeededFixture(work=work, edition=edition, blocks=blocks)
