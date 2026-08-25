# Citation Provenance Vault（引文核验库）

一个刻意"克制"的后端：**只保存人提交的主张和可追溯证据，不自己补资料，不调用任何外部 AI，不假装知道答案。**

- 技术栈：Python 3.12、FastAPI、SQLAlchemy 2、Alembic、PostgreSQL 16、pytest
- 系统不生成书名、不生成"原文"、不生成档案编号；所有字段都是提交者原样给出的
- 审核结论只能由人作出：`SUPPORTED` / `CONTRADICTED` / `INSUFFICIENT`
- 证据与源文本块通过 SHA-256 绑定；源块文本一旦变化，旧证据标记为 `STALE`，**绝不静默更新**，并从支持票数（`activeEvidenceCount`）中排除

---

## 原生验收路径

以下命令按顺序执行即为完整验收（需要本机有 Python 3.12 与 Docker）：

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d db
alembic upgrade head
pytest
uvicorn app.main:app
```

- 服务启动后：OpenAPI 文档在 `http://127.0.0.1:8000/docs`，OpenAPI Schema 在 `/openapi.json`，健康检查 `GET /health`
- 测试使用独立数据库 `vault_test`（不存在时由 `tests/conftest.py` 自动创建并迁移），不污染开发库 `vault`
- 可用环境变量 `DATABASE_URL` 覆盖连接串（参考 `.env.example`）；测试库可用 `TEST_DATABASE_URL` 覆盖

可选：载入合成演示数据（幂等，可重复执行）：

```bash
python scripts/seed_synthetic.py
```

---

## 合成夹具 vs 真实资料（重要）

本仓库**不包含任何真实书目元数据，也不抓取网络**。

- `fixtures/synthetic_hongloumeng_ch77.json` 是**合成夹具**：仅借用公共领域书名《红楼梦》演示第七十七回场景的核验流程
- 其中的回目、正文、版本标签、页码（`SYN-P77-001` 等）**全部是人为编造的**，不对应任何真实版本、真实页码或真实原文，**禁止作为引用依据**
- 夹具文件顶层带 `"synthetic": true` 标记和 `notice` 声明；加载器拒绝加载未声明 `synthetic` 的夹具
- 真实资料必须由人通过 API 逐条提交（作品名、版本标签、年份、页块文本、主张原句），系统不会代为补全

---

## 数据模型

| 模型 | 说明 |
| --- | --- |
| `Work` | 作品。`title` 为提交原标题；`normalizedTitle` 由标题确定性派生（小写、去标点、压缩空白），仅用于排序 |
| `Edition` | 实体版本。`editionLabel` 为提交者给出的版本标签；`editionYear` 可空 |
| `SourceBlock` | 页图文本块。由 `(editionId, pageLabel, blockSeq)` 唯一确定；`text` 附 `sha256` |
| `Claim` | 待核验主张。`quoteText` **原样保存提交者给出的原句** |
| `EvidenceLink` | 证据连接：`editionId`、`pageLabel`、`blockSeq`、`charStart`/`charEnd`（半开区间）、提交时的 `sourceSha256`、`status`（`ACTIVE`/`STALE`） |
| `ReviewDecision` | 不可变审核记录：每主张内递增 `seq`、`verdict`、`reviewer`、`rationale`、`idempotencyKey` |

关键语义：

- **当前结论**：主张的当前结论由该主张**最新审核序号**（`seq` 最大）的记录决定；无审核时为 `null`（即尚未核验，不代表 INSUFFICIENT 结论）
- **哈希失效**：`PATCH /blocks/{id}` 修改块文本并重算 SHA-256 时，同一事务内把引用旧哈希的 `ACTIVE` 证据标记为 `STALE`。旧证据的字符区间和旧哈希原样保留，可审计；`activeEvidenceCount` 只统计 `ACTIVE`
- **并发审核**：审核在事务内对主张行加 `SELECT ... FOR UPDATE`。两个审核员基于同一 `expectedReviewSeq` 并发提交时，一个成功（201），另一个收到 **409 `REVIEW_SEQ_CONFLICT`**，需刷新序号后重试
- **幂等**：审核请求必须带 `Idempotency-Key` 请求头；重复提交同一键返回首次结果（200），不产生新记录。键跨主张复用返回 409
- **检索排序（固定）**：`normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC`。其中 `editionYear` 取该主张全部证据连接所涉版本的最小年份，无证据则为 `NULL`
- **分页**：`GET /claims` 与 `GET /works/{workId}/claims` 支持 `limit`（1–100，默认 20）与 `offset`，返回 `{items, total, limit, offset}`
- **统一错误格式**：所有错误返回 `{"error": {"code", "message", "details"?}}`，422 校验错误 code 为 `VALIDATION_ERROR`

---

## API 一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/works` | 创建作品 |
| GET | `/works` / `/works/{id}` | 作品列表 / 详情 |
| POST | `/works/{workId}/editions` | 创建版本 |
| GET | `/works/{workId}/editions` | 版本列表 |
| POST | `/editions/{editionId}/blocks` | 创建页块（服务端计算 SHA-256） |
| GET | `/editions/{editionId}/blocks` | 页块列表 |
| PATCH | `/blocks/{id}` | 修改块文本（重算哈希并标记 STALE 证据） |
| POST | `/claims` | 创建主张（原句原样保存） |
| GET | `/claims?workId=&limit=&offset=` | 分页检索（固定排序） |
| GET | `/works/{workId}/claims` | 按作品检索主张 |
| GET | `/claims/{id}` | 主张详情（当前结论、证据、审核历史） |
| POST | `/claims/{id}/evidence` | 添加证据连接（校验块存在、哈希快照、字符区间） |
| POST | `/claims/{id}/reviews` | 提交审核结论（需 `Idempotency-Key` 头与 `expectedReviewSeq`） |

审核请求示例：

```bash
curl -X POST http://127.0.0.1:8000/claims/1/reviews \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: reviewer-a-20260825-001' \
  -d '{"reviewer":"reviewer-a","verdict":"SUPPORTED","rationale":"块文本字符区间与主张一致","expectedReviewSeq":0}'
```

---

## 测试

```bash
pytest
```

覆盖：

- `tests/test_claim_lifecycle.py`：原句保存、证据字符区间校验、三种结论、序号推进、幂等重放、缺幂等键 400、统一错误格式
- `tests/test_evidence_stale.py`：块哈希变化后旧证据标记 `STALE`、不计入支持票数、新证据正常 `ACTIVE`、相同文本重复修订不误伤
- `tests/test_concurrent_review.py`：同 `expectedReviewSeq` 并发 → 一成一 409；同幂等键并发 → 一成一重放
- `tests/test_pagination_sorting.py`：固定排序键（含 `NULLS LAST`）、分页无重复无遗漏、重复翻页稳定、按作品过滤
- `tests/test_synthetic_fixture.py`：合成夹具标记、虚构页码、seed 幂等、证据字符区间可回放
