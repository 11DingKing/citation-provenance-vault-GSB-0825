# Citation Provenance Vault

一个**克制**的核验库：只保存人提交的主张和可追溯证据，不自己补资料，不调用外部 AI，不假装知道答案。所有结论都来自人工审核，每条证据都带提交时的源文本哈希，源文本一旦变化，旧证据会被标记为 `STALE` 并从有效证据计数中排除。

## 设计原则

- **只存人提交的内容**：`Claim.submitter_statement` 原样保存提交者给出的句子，不做改写、不做补全。
- **不调用外部 AI**：代码中没有任何模型/生成式调用。
- **可追溯证据**：`EvidenceLink` 记录 `editionId`、页码、块序号、精确字符区间 `[charStart, charEnd)`，以及提交时的 `sourceSha256`。
- **哈希失效不静默更新**：源块文本被修订导致哈希变化时，旧证据标记为 `STALE`，`activeEvidenceCount` 不计入它。
- **审核不可变**：`ReviewDecision` 只追加；一个主张的当前结论由最新 `reviewSeq` 决定。
- **乐观并发 + 幂等**：审核必须带 `expectedReviewSeq`，并发冲突返回 `409`；相同 `Idempotency-Key` 重放同一结论。
- **固定排序**：按作品检索主张时固定为 `normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC`。

## 技术栈

Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · pytest

## 原生验收路径

按顺序执行以下命令即可完成从零到通过测试：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d db
alembic upgrade head
pytest
uvicorn app.main:app
```

- 数据库连接默认从环境变量 `DATABASE_URL` 读取，未设置时使用 `postgresql+psycopg2://citation:citation@localhost:5432/citation`。
- 可复制 `.env.example` 为 `.env` 进行本地覆盖。
- 应用启动后访问：
  - Swagger UI: http://localhost:8000/docs
  - OpenAPI: http://localhost:8000/openapi.json
  - 健康检查: http://localhost:8000/health

测试默认连接 `postgresql+psycopg2://citation:citation@localhost:5432/citation_test`，首次运行会自动创建该数据库并执行迁移。可用 `DATABASE_URL` 环境变量覆盖。

## 数据模型

| 模型 | 说明 |
| --- | --- |
| `Work` | 作品。`normalizedTitle` 用于排序，`displayTitle`/`authorDisplay`/`note` 均按提交者输入保存。 |
| `Edition` | 实体版本。`editionYear` 可空，排序时 `NULLS LAST`。 |
| `SourceBlock` | 页图文本块。`(editionId, pageNumber, blockSeq)` 唯一；`sha256` 为文本哈希。 |
| `Claim` | 待核验主张。`submitterStatement` 原样保存；`currentReviewSeq`/`currentConclusion` 为最新审核的冗余字段。 |
| `EvidenceLink` | 证据连接。含精确字符区间与提交时哈希；`status` 为 `ACTIVE`/`STALE`。 |
| `ReviewDecision` | 不可变审核记录。`(claimId, reviewSeq)` 唯一；`idempotencyKey` 全局唯一；`conclusion` 只能是 `SUPPORTED`/`CONTRADICTED`/`INSUFFICIENT`。 |

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/works` | 创建作品 |
| GET | `/works` / `/works/{id}` | 列表/查询 |
| POST | `/editions` | 创建版本 |
| POST | `/source-blocks` | 创建源文本块 |
| PATCH | `/source-blocks/{id}` | 修订源文本（会把哈希不匹配的旧证据标记为 STALE） |
| POST | `/claims` | 创建主张（可同时附带证据） |
| GET | `/claims/{id}` | 查询主张详情 |
| POST | `/claims/{id}/evidence-links` | 为已有主张追加证据 |
| GET | `/works/{workId}/claims` | 按作品检索主张（分页、固定排序） |
| POST | `/claims/{id}/reviews` | 提交审核（需 `Idempotency-Key` 头与 `expectedReviewSeq`） |
| GET | `/claims/{id}/reviews` | 查看审核历史 |

### 统一错误格式

```json
{
  "error": {
    "code": "REVIEW_SEQ_CONFLICT",
    "message": "Expected review_seq 0 but current is 1",
    "details": { "expectedReviewSeq": 0, "currentReviewSeq": 1 }
  }
}
```

### 审核并发与幂等

- 请求头必须带 `Idempotency-Key`。同一 key 重放返回首次结果（`200`），不会产生新记录。
- 请求体带 `expectedReviewSeq`。服务端在事务内 `SELECT ... FOR UPDATE` 锁定主张行；若当前序号不匹配，返回 `409 REVIEW_SEQ_CONFLICT`。两个审核员基于同一 `expectedReviewSeq` 并发决策时，恰好一个成功（`201`），另一个得到 `409`。

### 分页

`GET /works/{workId}/claims?limit=&offset=`，返回：

```json
{ "items": [...], "total": 0, "limit": 20, "offset": 0 }
```

`limit` 默认 20、最大 100。排序固定为 `normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC`，其中 `editionYear` 取该主张全部证据所关联版本的最小年份（无证据则为 `NULL`）。

## 合成夹具与真实资料的区别

仓库内的 `tests/fixtures/dream_of_red_chamber.py` 是**合成测试夹具**，仅用于跑通代码路径：

- 作品标题、版本标签均带“合成测试”“SYNTHETIC”字样。
- `editionYear` 为 `None`，版本标签为 `SYNTHETIC-EDITION-FOR-TESTS-NO-REAL-METADATA`。
- `pageNumber`/`blockSeq` 是从 1 开始的占位序号，**不对应任何真实纸质/影印本页码**。
- 源文本以 `[合成测试文本·非任何版本原文]` 开头，内容是占位说明，**不是任何版本的原文**，不得作为引文依据。
- 主张语句以“提交者原句：”开头并标注“非系统生成”，用于验证原句保留。

本系统**不抓取网络、不内置真实书目元数据、不生成“原文”**。生产使用时，所有作品、版本、源块文本、主张与证据都必须由人提交，系统只负责保存、哈希校验与审核流转。

## 测试

```bash
pytest
```

覆盖：
- 哈希失效：源文本修订后旧证据标记 `STALE` 并从有效计数中排除；同值更新不失效；越界字符区间与缺失块被拒。
- 并发审核：同 `expectedReviewSeq` 并发时一成一败（`409`）；幂等键重放；缺失幂等键被拒。
- 稳定分页：多页结果无重复、无遗漏，与全量顺序一致；排序满足 `NULLS LAST`；不存在的作品返回 `404`。
- 合成夹具：种子数据被显式标注为合成数据，字符区间均在源文本长度内。
