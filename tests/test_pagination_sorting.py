def _claim_with_evidence(client, helpers, work, edition, quote):
    claim = helpers.create_claim(client, work["id"], quote=quote)
    if edition is not None:
        helpers.add_evidence(client, claim["id"], edition["id"], 0, 5)
    return claim


def test_fixed_sort_order_and_stable_pagination(client, helpers):
    work_alpha = helpers.create_work(client, "Alpha Almanac")
    edition_1999 = helpers.create_edition(
        client, work_alpha["id"], label="alpha-1999", year=1999
    )
    edition_null = helpers.create_edition(
        client, work_alpha["id"], label="alpha-null", year=None
    )
    helpers.create_block(client, edition_1999["id"])
    helpers.create_block(client, edition_null["id"])

    work_zeta = helpers.create_work(client, "Zeta Anthology")
    edition_2020 = helpers.create_edition(
        client, work_zeta["id"], label="zeta-2020", year=2020
    )
    helpers.create_block(client, edition_2020["id"])

    work_cjk = helpers.create_work(client, "红楼梦（分页测试）")

    records = []

    c_a2_null_edition = _claim_with_evidence(
        client, helpers, work_alpha, edition_null, "alpha-null-edition"
    )
    records.append((work_alpha["normalized_title"], None, c_a2_null_edition["id"]))

    c_a1 = _claim_with_evidence(
        client, helpers, work_alpha, edition_1999, "alpha-1999-a"
    )
    records.append((work_alpha["normalized_title"], 1999, c_a1["id"]))

    c_z2_no_evidence = _claim_with_evidence(
        client, helpers, work_zeta, None, "zeta-no-evidence"
    )
    records.append((work_zeta["normalized_title"], None, c_z2_no_evidence["id"]))

    c_a3_no_evidence = _claim_with_evidence(
        client, helpers, work_alpha, None, "alpha-no-evidence"
    )
    records.append((work_alpha["normalized_title"], None, c_a3_no_evidence["id"]))

    c_c1 = _claim_with_evidence(client, helpers, work_cjk, None, "cjk-1")
    records.append((work_cjk["normalized_title"], None, c_c1["id"]))

    c_a4 = _claim_with_evidence(
        client, helpers, work_alpha, edition_1999, "alpha-1999-b"
    )
    records.append((work_alpha["normalized_title"], 1999, c_a4["id"]))

    c_z1 = _claim_with_evidence(
        client, helpers, work_zeta, edition_2020, "zeta-2020"
    )
    records.append((work_zeta["normalized_title"], 2020, c_z1["id"]))

    c_c2 = _claim_with_evidence(client, helpers, work_cjk, None, "cjk-2")
    records.append((work_cjk["normalized_title"], None, c_c2["id"]))

    expected_ids = [
        rid
        for _, _, rid in sorted(
            records,
            key=lambda r: (r[0], r[1] is None, r[1] if r[1] is not None else 0, r[2]),
        )
    ]

    page_one = client.get("/claims", params={"limit": 3, "offset": 0}).json()
    page_two = client.get("/claims", params={"limit": 3, "offset": 3}).json()
    page_three = client.get("/claims", params={"limit": 3, "offset": 6}).json()

    assert page_one["total"] == 8
    assert [item["id"] for item in page_one["items"]] == expected_ids[0:3]
    assert [item["id"] for item in page_two["items"]] == expected_ids[3:6]
    assert [item["id"] for item in page_three["items"]] == expected_ids[6:8]

    paged_ids = [
        item["id"]
        for page in (page_one, page_two, page_three)
        for item in page["items"]
    ]
    assert paged_ids == expected_ids
    assert len(set(paged_ids)) == 8

    repeat = client.get("/claims", params={"limit": 3, "offset": 0}).json()
    assert [item["id"] for item in repeat["items"]] == expected_ids[0:3]

    scoped = client.get(
        f"/works/{work_alpha['id']}/claims", params={"limit": 50}
    ).json()
    assert scoped["total"] == 4
    assert [item["id"] for item in scoped["items"]] == [
        c_a1["id"],
        c_a4["id"],
        c_a2_null_edition["id"],
        c_a3_no_evidence["id"],
    ]

    scoped_missing = client.get("/works/99999/claims")
    assert scoped_missing.status_code == 404
    assert scoped_missing.json()["error"]["code"] == "WORK_NOT_FOUND"
