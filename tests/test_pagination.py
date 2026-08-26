"""Tests for stable, deterministic pagination and the fixed sort order."""
from __future__ import annotations

from tests.helpers import (
    create_claim,
    create_edition,
    create_source_block,
    create_work,
    evidence_payload,
)


def _claim_with_edition_year(client, work_id, text, year):
    edition = create_edition(client, work_id, f"Ed {year}", year=year)
    block = create_source_block(client, edition["id"], "p", 0, f"text for {year}")
    return create_claim(
        client, work_id, text, evidence=[evidence_payload(block, 0, 4)]
    )


def test_claims_sorted_by_edition_year_nulls_last_then_claim_id(client):
    work = create_work(client, "Sorting Work")
    wid = work["id"]

    # Insert in a deliberately unsorted order.
    c_none = create_claim(client, wid, "no-edition claim (year None)")
    c_2010 = _claim_with_edition_year(client, wid, "claim 2010", 2010)
    c_1990 = _claim_with_edition_year(client, wid, "claim 1990", 1990)

    resp = client.get(f"/works/{wid}/claims", params={"limit": 50, "offset": 0})
    assert resp.status_code == 200
    items = resp.json()["items"]
    ordered_ids = [i["id"] for i in items]

    # editionYear ASC NULLS LAST -> 1990, 2010, then the year-less claim last.
    assert ordered_ids == [c_1990["id"], c_2010["id"], c_none["id"]]


def test_pagination_is_stable_and_non_overlapping(client):
    work = create_work(client, "Pagination Work")
    wid = work["id"]

    # 7 claims all sharing the same edition year -> claimId ASC breaks ties.
    created = [
        _claim_with_edition_year(client, wid, f"claim #{n}", 2000) for n in range(7)
    ]
    expected_ids = [c["id"] for c in created]  # already ascending by id

    page1 = client.get(f"/works/{wid}/claims", params={"limit": 3, "offset": 0}).json()
    page2 = client.get(f"/works/{wid}/claims", params={"limit": 3, "offset": 3}).json()
    page3 = client.get(f"/works/{wid}/claims", params={"limit": 3, "offset": 6}).json()

    assert page1["page"]["total"] == 7
    ids1 = [i["id"] for i in page1["items"]]
    ids2 = [i["id"] for i in page2["items"]]
    ids3 = [i["id"] for i in page3["items"]]

    # No overlaps, no gaps, and the concatenation matches the full sorted order.
    assert ids1 + ids2 + ids3 == expected_ids
    assert len(set(ids1 + ids2 + ids3)) == 7


def test_repeated_query_returns_identical_order(client):
    work = create_work(client, "Deterministic Work")
    wid = work["id"]
    for n in range(5):
        _claim_with_edition_year(client, wid, f"c{n}", 1888)

    first = [i["id"] for i in client.get(f"/works/{wid}/claims").json()["items"]]
    second = [i["id"] for i in client.get(f"/works/{wid}/claims").json()["items"]]
    assert first == second
