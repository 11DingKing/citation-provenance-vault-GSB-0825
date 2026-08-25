import threading


def test_concurrent_reviews_same_expected_seq_one_wins(client, helpers):
    work = helpers.create_work(client, "并发作品")
    claim = helpers.create_claim(client, work["id"], quote="并发主张")

    barrier = threading.Barrier(2)
    statuses: list[int] = []

    def post_review(key: str) -> None:
        barrier.wait()
        response = helpers.review(client, claim["id"], "SUPPORTED", 0, key)
        statuses.append(response.status_code)

    t1 = threading.Thread(target=post_review, args=("conc-key-1",))
    t2 = threading.Thread(target=post_review, args=("conc-key-2",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert sorted(statuses) == [201, 409]

    detail = client.get(f"/claims/{claim['id']}").json()
    assert detail["current_review_seq"] == 1
    assert detail["current_verdict"] == "SUPPORTED"
    assert len(detail["reviews"]) == 1

    retry = helpers.review(client, claim["id"], "INSUFFICIENT", 1, "conc-key-3")
    assert retry.status_code == 201
    assert retry.json()["seq"] == 2

    detail = client.get(f"/claims/{claim['id']}").json()
    assert detail["current_review_seq"] == 2
    assert detail["current_verdict"] == "INSUFFICIENT"


def test_concurrent_same_idempotency_key_is_deduped(client, helpers):
    work = helpers.create_work(client, "幂等作品")
    claim = helpers.create_claim(client, work["id"], quote="幂等主张")

    barrier = threading.Barrier(2)
    outcomes: list[tuple[int, int]] = []

    def post_review() -> None:
        barrier.wait()
        response = helpers.review(
            client, claim["id"], "SUPPORTED", 0, "shared-key"
        )
        outcomes.append((response.status_code, response.json()["seq"]))

    t1 = threading.Thread(target=post_review)
    t2 = threading.Thread(target=post_review)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert sorted(status for status, _ in outcomes) == [200, 201]
    assert [seq for _, seq in outcomes] == [1, 1]

    detail = client.get(f"/claims/{claim['id']}").json()
    assert detail["current_review_seq"] == 1
    assert len(detail["reviews"]) == 1
