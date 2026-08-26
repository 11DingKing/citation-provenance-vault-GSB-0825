# Citation Provenance Vault

一个很克制的核验库后端：只保存**人提交的主张**和**可追溯证据**。

- 不调用任何外部 AI，不补全资料，不替任何人"知道答案"。
- 创建主张时原样保存提交者给出的原句，不改写。
- 证据连接记录 `editionId`、页码、块序号、精确字符区间和提交时的 `sourceSha256`，并留存提交时刻的原文截取快照。
- 审核结论只有 `SUPPORTED` / `CONTRADICTED` / `INSUFFICIENT`；主张的当前结论由最新审核序号（`seq` 最大者）决定。
- 源块哈希变化时，旧证据**绝不静默更新**：标记为 `STALE` 并从支持计数（`activeEvidence`）中排除。
- 审核记录 `ReviewDecision` 不可变（数据库触发器禁止 UPDATE/DELETE）。
- 审核接口以 `Idempotency-Key` 去重；并发审核以 `expectedReviewSeq` 做乐观并发控制，同序号竞争时一个成功（201）、一个 409。
- 检索排序固定：`normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC`，分页稳定。

## 技术栈

Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · pytest

## 原生验收路径（可执行）

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d db
alembic upgrade head
pytest
uvicorn app.main:app
```

启动后可访问 OpenAPI 文档：`http://localhost:8000/docs`（`/openapi.json`）。

数据库默认连接串为 `postgresql+psycopg://cpv:cpv@localhost:5441/cpv`（compose 将容器 5432 映射到宿主机 5441，避免与本机其他 PostgreSQL 冲突）；可用环境变量 `DATABASE_URL` 覆盖。

可选：播种演示用合成夹具：

```bash
python -m app.fixtures
```

## 关于合成夹具（重要）

`python -m app.fixtures` 播种的数据**全部是手工编造的合成数据**，仅用于联调与演示：

- 虽借用《红楼梦》第七十七回的回目作为示例题材，但**文本块是概述性占位文字，不是任何真实版本的原文**；
- **页码是顺序编号，不对应任何真实出版物**；
- 不声称、也不应被当作真实书目元数据。

本仓库不抓取网络内容。任何真实资料的录入，都应由提交者自行提供原句与证据出处。

## API 概览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/works` | 创建作品 |
| GET | `/works/{id}` | 查询作品 |
| POST | `/editions` | 创建实体版本 |
| POST | `/editions/{id}/blocks` | 创建页图文本块（自动计算 sha256） |
| PATCH | `/editions/{id}/blocks` | 更新块文本（重算哈希，失配旧证据标记 `STALE`） |
| POST | `/claims` | 创建主张（原样保存原句） |
| GET | `/claims/{id}` | 主张详情（含证据与审核历史、当前结论） |
| GET | `/claims?workId=&limit=&offset=` | 按作品检索主张，固定排序分页 |
| POST | `/claims/{id}/evidence` | 添加证据连接 |
| POST | `/claims/{id}/reviews` | 审核（需 `Idempotency-Key` 头与 `expectedReviewSeq`） |

## 统一错误格式

```json
{"error": {"code": "NOT_FOUND", "message": "claim 42 not found", "details": {"resource": "claim", "id": 42}}}
```

`code` 取值：`NOT_FOUND` / `CONFLICT` / `VALIDATION_ERROR` / `METHOD_NOT_ALLOWED` / `HTTP_ERROR` / `INTERNAL`。

## 测试

`pytest` 需要本地 PostgreSQL（`docker compose up -d db`）。测试使用独立的 `cpv_test` 数据库（每次运行自动重建并执行迁移），覆盖：

- 哈希失效（源块变更 → 证据 `STALE` 且不计入支持数，旧哈希不被改写）；
- 并发审核（同一 `expectedReviewSeq` 下两个审核员 → 一个 201、一个 409）；
- 幂等（同一 `Idempotency-Key` 重放返回同一记录，不产生新行）；
- 稳定分页（固定排序下重复请求结果一致、跨页无重不漏）。
