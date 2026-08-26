"""合成夹具（SYNTHETIC FIXTURE）。

本脚本播种的全部数据都是为联调/演示手工编造的合成数据：
- 虽借用《红楼梦》第七十七回的回目名作为示例题材，
- 但文本块内容是概述性的合成占位文字，不是真实版本原文；
- 页码是顺序编号，不对应任何真实出版物的页码；
- 不代表任何真实书目元数据。

运行：python -m app.fixtures
"""
from sqlalchemy import select

from .db import SessionLocal
from .hashing import sha256_text
from .models import (
    Claim,
    Edition,
    EvidenceLink,
    EvidenceStatus,
    ReviewDecision,
    ReviewVerdict,
    SourceBlock,
    Work,
)

SYNTHETIC_TAG = "[SYNTHETIC-FIXTURE 合成夹具，非真实资料]"

BLOCK_TEXTS = [
    f"{SYNTHETIC_TAG} 第七十七回情节示意之一：俏丫鬟抱屈，被逐出园；此处为合成占位概述文字。",
    f"{SYNTHETIC_TAG} 第七十七回情节示意之二：宝玉夜探，二人诀别；此处为合成占位概述文字。",
    f"{SYNTHETIC_TAG} 第七十七回情节示意之三：美优伶斩情，出家为尼；此处为合成占位概述文字。",
]


def seed() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(Work).limit(1)) is not None:
            print("数据库非空，跳过夹具播种。")
            return

        work = Work(title="红楼梦（合成夹具示例）", normalized_title="红楼梦（合成夹具示例）")
        db.add(work)
        db.flush()

        edition = Edition(
            work_id=work.id,
            edition_year=None,  # 不声称真实出版年
            label=f"{SYNTHETIC_TAG} 虚构版本，页码为顺序编号，不对应真实出版物",
        )
        db.add(edition)
        db.flush()

        blocks = []
        for i, text in enumerate(BLOCK_TEXTS):
            block = SourceBlock(
                edition_id=edition.id,
                page_no=i + 1,
                block_index=0,
                text=text,
                sha256=sha256_text(text),
            )
            db.add(block)
            blocks.append(block)
        db.flush()

        claim = Claim(
            work_id=work.id,
            submitter="fixture",
            original_sentence="（夹具示例主张）第七十七回中，被逐的丫鬟与宝玉有过一次诀别会面。",
        )
        db.add(claim)
        db.flush()

        block = blocks[1]
        start, end = 0, len(block.text)
        link = EvidenceLink(
            claim_id=claim.id,
            edition_id=edition.id,
            page_no=block.page_no,
            block_index=block.block_index,
            char_start=start,
            char_end=end,
            source_sha256=block.sha256,
            excerpt=block.text[start:end],
            status=EvidenceStatus.ACTIVE,
        )
        db.add(link)

        db.add(ReviewDecision(
            claim_id=claim.id,
            seq=1,
            verdict=ReviewVerdict.SUPPORTED,
            reviewer="fixture-reviewer",
            rationale="夹具示例审核：证据来自合成块，仅用于演示流程。",
            idempotency_key="fixture-review-0001",
        ))
        db.commit()
        print(f"合成夹具已播种：work_id={work.id}, edition_id={edition.id}, claim_id={claim.id}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
