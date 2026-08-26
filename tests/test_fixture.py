"""Tests for the synthetic 红楼梦 (Dream of the Red Chamber) ch.77 fixture.

These assert the fixture is clearly SYNTHETIC: fake page labels, no claim to
real bibliographic page numbers, and hashes that are internally consistent.
"""
from __future__ import annotations

from tests.fixtures.dream_of_red_chamber import (
    SYNTHETIC_BLOCKS,
    seed_dream_of_red_chamber,
)
from app.services.hashing import sha256_text


def test_fixture_seeds_synthetic_dream_of_red_chamber(db_session):
    seeded = seed_dream_of_red_chamber(db_session)

    assert seeded.work.title == "红楼梦"
    # The chapter is referenced only inside clearly-marked synthetic text.
    assert any("第七十七回" in b.text for b in seeded.blocks)
    assert len(seeded.blocks) == len(SYNTHETIC_BLOCKS)


def test_fixture_page_labels_are_synthetic_not_real_page_numbers(db_session):
    seeded = seed_dream_of_red_chamber(db_session)
    for block in seeded.blocks:
        # Page markers are explicitly synthetic and never bare page numbers.
        assert block.page_label.startswith("synthetic-")
        assert not block.page_label.isdigit()


def test_fixture_blocks_flag_themselves_as_non_original(db_session):
    seeded = seed_dream_of_red_chamber(db_session)
    for block in seeded.blocks:
        assert "合成文本" in block.text  # "synthetic text" marker
        assert "非原文" in block.text  # "not the original text" marker


def test_fixture_hashes_are_self_consistent(db_session):
    seeded = seed_dream_of_red_chamber(db_session)
    for block in seeded.blocks:
        assert block.content_sha256 == sha256_text(block.text)
        assert len(block.content_sha256) == 64
