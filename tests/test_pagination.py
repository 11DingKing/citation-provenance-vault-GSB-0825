def _mk_work(client, title, normalized):
    return client.post("/works", json={"title": title, "normalizedTitle": normalized}).json()["id"]


def _mk_edition(client, work_id, year):
    return client.post("/editions", json={
        "workId": work_id, "editionYear": year, "label": "合成版本",
    }).json()["id"]


def _mk_claim(client, work_id, n):
    return client.post("/claims", json={
        "workId": work_id, "submitter": "p", "originalSentence": f"主张{n}",
    }).json()["claimId"]


def _mk_evidence(client, claim_id, edition_id):
    block = client.post(f"/editions/{edition_id}/blocks", json={
        "pageNo": 1, "blockIndex": 0, "text": f"块{claim_id}",
    }).json()
    r = client.post(f"/claims/{claim_id}/evidence", json={
        "editionId": edition_id, "pageNo": 1, "blockIndex": 0,
        "charStart": 0, "charEnd": len(block["text"]), "sourceSha256": block["sha256"],
    })
    assert r.status_code == 201


def test_fixed_sort_nulls_last_and_claim_id_tiebreak(client):
    # 构造：同一 normalizedTitle 下 editionYear 有值/为空混合，验证 NULLS LAST 与 claimId 决胜；
    # 再验证跨作品按 normalizedTitle ASC 排序。
    work_a = _mk_work(client, "红楼梦", "hong lou meng")
    work_b = _mk_work(client, "唐诗三百首", "tang shi san bai shou")

    ed_1990 = _mk_edition(client, work_a, 1990)
    ed_null = _mk_edition(client, work_a, None)

    c1 = _mk_claim(client, work_a, 1)  # 挂到无年份版本
    _mk_evidence(client, c1, ed_null)
    c2 = _mk_claim(client, work_a, 2)  # 无证据 → year NULL
    c3 = _mk_claim(client, work_a, 3)  # 挂到 1990 版本
    _mk_evidence(client, c3, ed_1990)
    c4 = _mk_claim(client, work_b, 4)  # 另一作品

    page = client.get("/claims", params={"limit": 100}).json()
    assert page["total"] == 4
    ids = [i["claimId"] for i in page["items"]]
    # 红楼梦（c3 有年份在前；c1、c2 NULLS LAST 按 claimId ASC），再唐诗
    assert ids == [c3, c1, c2, c4]

    years = {i["claimId"]: i["editionYear"] for i in page["items"]}
    assert years[c3] == 1990
    assert years[c1] is None and years[c2] is None

    # 按作品过滤
    page_a = client.get("/claims", params={"workId": work_a}).json()
    assert [i["claimId"] for i in page_a["items"]] == [c3, c1, c2]
    assert page_a["total"] == 3


def test_stable_pagination(client):
    work = _mk_work(client, "稳定排序作品", "稳定排序作品")
    ids = [_mk_claim(client, work, n) for n in range(25)]

    def fetch_all():
        collected, offset = [], 0
        while True:
            page = client.get("/claims", params={"workId": work, "limit": 10, "offset": offset}).json()
            collected.extend(page["items"])
            assert page["total"] == 25
            if offset + 10 >= 25:
                break
            offset += 10
        return [i["claimId"] for i in collected]

    first = fetch_all()
    second = fetch_all()
    assert first == second
    assert first == sorted(ids)
    assert len(set(first)) == 25
