# Citation Provenance Vault

A deliberately **restrained** verification service. It stores the claims people
submit and the evidence they can trace back to a source — and nothing more.

It **does not**:

- call any external AI or LLM,
- scrape the web,
- invent book titles, "original quotations", archive numbers, or page numbers,
- silently "fix" evidence when the underlying text changes.

If the vault doesn't know something, it says so (a claim stays `PENDING`); it
never fills the gap with fabricated material. This is a direct response to being
burned by AI-invented titles, "source text", and archive IDs.

---

## What it stores

| Model | Purpose |
|-------|---------|
| `Work` | An abstract creative work (e.g. a novel). Holds a `normalizedTitle` used as the deterministic sort key. |
| `Edition` | A concrete edition of a work. `year` is nullable (unknown years sort last). |
| `SourceBlock` | A transcribed text block at a `(pageLabel, blockIndex)` location, with a canonical `contentSha256`. |
| `Claim` | A submitter's assertion. Stores the **exact** `originalText` verbatim — never rewritten or enriched. |
| `EvidenceLink` | Ties a claim to an exact `[charStart, charEnd)` span of a source block, pinning the `sourceSha256` observed at submission. |
| `ReviewDecision` | An **append-only, immutable** reviewer verdict. Never mutated or deleted. |

### Core invariants

- **Verbatim claims.** `Claim.originalText` is stored exactly as submitted. No
  trimming, summarizing, translating, or AI enrichment.
- **Traceable evidence.** Each `EvidenceLink` records `editionId`, `pageLabel`,
  `blockIndex`, an exact character interval, and the submitter's `sourceSha256`.
- **Current status = latest sequence.** A claim's current status is the verdict
  of its highest-`seq` `ReviewDecision`. With no decisions it is `PENDING`.
  Verdicts are limited to `SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT`.
- **Hash drift → STALE, never silent update.** If a source block is
  re-transcribed and its hash changes, evidence links pinned to the old hash are
  marked `STALE` and **excluded from the support count**. Old evidence keeps its
  original pinned `sourceSha256` — it is not repointed at the new text.
- **Idempotent, concurrency-safe reviews.** A repeated review request carrying
  the same `Idempotency-Key` returns the already-recorded decision. Two
  reviewers acting on the same `expectedReviewSeq` produce exactly **one 201 and
  one 409**.

---

## API

Field names on the wire are **camelCase** (`editionId`, `sourceSha256`,
`expectedReviewSeq`, …).

| Method & path | Description |
|---------------|-------------|
| `POST /works` | Create a work. |
| `GET /works` | List works (paginated). |
| `GET /works/{workId}` | Fetch a work. |
| `POST /editions` | Create an edition. |
| `GET /editions/{editionId}` | Fetch an edition. |
| `POST /source-blocks` | Create a source block (computes `contentSha256`). |
| `GET /source-blocks/{blockId}` | Fetch a source block. |
| `PUT /source-blocks/{blockId}` | Re-transcribe text; drifting evidence becomes `STALE`. |
| `POST /claims` | Create a claim (with optional evidence). |
| `GET /claims/{claimId}` | Fetch a claim with derived status & support count. |
| `GET /works/{workId}/claims` | **Retrieve claims by work**, fixed order (below), paginated. |
| `POST /claims/{claimId}/reviews` | Submit a review. **Requires `Idempotency-Key` header.** |
| `GET /claims/{claimId}/reviews` | List a claim's decision log. |

### Fixed retrieval order

`GET /works/{workId}/claims` always sorts by:

```
normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC
```

`editionYear` is the minimum edition year across a claim's evidence editions;
claims without one sort last. The final `claimId` tiebreaker makes ordering a
**total order**, so pagination (`limit`/`offset`) is stable — no overlaps, no
gaps, identical results across repeated queries.

### Pagination

List endpoints return:

```json
{
  "items": [ ... ],
  "page": { "total": 7, "limit": 3, "offset": 0, "count": 3 }
}
```

`limit` defaults to `DEFAULT_PAGE_SIZE` (20) and is capped at `MAX_PAGE_SIZE`
(100).

### Unified error format

Every error uses one envelope:

```json
{ "error": { "code": "CONFLICT", "message": "…", "details": { } } }
```

Codes include `NOT_FOUND`, `VALIDATION_ERROR`, `CONFLICT`.

### OpenAPI

- Live docs at `/docs`, raw schema at `/openapi.json` when the server is running.
- A generated snapshot is committed as [`openapi.json`](./openapi.json).

---

## Synthetic fixtures vs. real material

> **The test fixture is 100% synthetic. It is NOT real bibliographic data.**

The fixture in
[`tests/fixtures/dream_of_red_chamber.py`](./tests/fixtures/dream_of_red_chamber.py)
seeds a work titled 《红楼梦》 and references **chapter 77** — but:

- The text blocks are short, **original, paraphrase-style placeholder sentences**
  written only for testing. They are explicitly marked `【合成文本·非原文】`
  ("synthetic text · not the original") and are **not** the actual wording of
  Cao Xueqin's novel.
- Page markers are deliberately fake strings like `synthetic-p077-a`. They are
  **not** real printed page numbers of any edition — the vault never claims a
  real page number it cannot verify.
- The edition label, publisher, and year are invented placeholders used only to
  exercise ordering and hashing logic.

Real material, by contrast, would enter the system only through the API as
human-submitted claims, editions, and transcribed source blocks — each carrying
its own submitter-provided hash. The vault stores what people give it; it does
not fetch or synthesize any of it.

---

## Native acceptance path

Requires Python 3.12, Docker, and Docker Compose. Every command below is meant
to be run from the project root and is executable as-is.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d db              # PostgreSQL 16 on host port 5443
alembic upgrade head
pytest
uvicorn app.main:app                 # add --reload for development
```

Then browse to <http://127.0.0.1:8000/docs>.

### Configuration

Settings load from the environment or a local `.env` (see
[`.env.example`](./.env.example)). The default `DATABASE_URL` matches
`docker-compose.yml`:

```
postgresql+psycopg://cpv:cpv@localhost:5443/cpv
```

> **Note on the port:** host port **5443** is used (mapped to the container's
> 5432) to avoid colliding with other local PostgreSQL instances. Change the
> mapping in `docker-compose.yml` and `DATABASE_URL` together if you prefer a
> different port.

`pytest` runs against a dedicated `<db>_test` database that it creates
automatically, so tests never clobber development data.

---

## Project layout

```
app/
  config.py            # env-driven settings
  database.py          # engine, session, declarative base
  errors.py            # unified error envelope + handlers
  models/              # Work, Edition, SourceBlock, Claim, EvidenceLink, ReviewDecision
  schemas/             # camelCase Pydantic request/response models
  services/            # hashing, staleness, review concurrency, sorting/pagination
  api/                 # routers, dependencies, serializers
  main.py              # app wiring + OpenAPI metadata
alembic/               # migration environment + 0001_initial
tests/                 # hashing/staleness, concurrent review, stable pagination, fixture
```
