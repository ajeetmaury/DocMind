# DocMind Development Roadmap

## Scope and repository baseline

Phase 1 established the FastAPI entry point, environment configuration, CORS, and a liveness endpoint. Phase 2 adds the PostgreSQL/pgvector persistence foundation while preserving those behaviors. Authentication and endpoint work remain later tasks.

## Phases

### Phase 0 — Architecture and initial planning (complete)

**Deliverables:** `docs/architecture.md`, `docs/database-design.md`, `docs/development-roadmap.md`, and root `AGENTS.md`.

**Exit criteria:** architecture boundaries, initial data model, technology/dependency plan, risks, and phased sequence are documented. No application runtime or packages are added.

### Phase 1 — Repository and local development foundation (complete)

- Add root overview, safe `.env.example`, `.gitignore`, frontend/backend manifests, and Docker Compose configuration.
- Establish pinned, compatible versions and a local service health check for PostgreSQL/pgvector and Ollama.
- Add minimal Next.js and FastAPI entry points, configuration validation, structured logs, and `/api/v1/health`.
- Add GitHub Actions checks for formatting, static checks, tests, and builds.

**Exit criteria:** a developer can follow the README to start both services locally; no secrets are tracked; CI validates a clean baseline.

### Phase 2 — PostgreSQL and pgvector integration

- Add a pgvector-enabled PostgreSQL Compose service with persistent storage, environment-based credentials, and a health check.
- Add synchronous SQLAlchemy engine/session management and the six core user, document, chunk, chat, chat-document, and message models.
- Add an initial Alembic migration that safely enables pgvector before creating `vector(384)` columns.
- Add offline model/configuration tests and opt-in integration checks using a dedicated test database URL.
- Document setup, settings, architecture, and migration commands.

**Exit criteria:** migrations run from an empty database; schema and model metadata agree; tests pass with database integration checks skipped or run only against an explicitly configured test database. Authentication remains unimplemented.

### Phase 3 — PDF upload and ingestion

- Add a private local storage adapter, upload validation, owner-scoped document listing/detail/deletion, and per-owner SHA-256 duplicate detection.
- Extract page text and metadata with PyMuPDF; reject empty, encrypted, malformed, and image-only/no-text PDFs.
- Chunking, embedding, durable ingestion jobs, and retries are deferred.

**Phase 3 implementation boundary:** a valid text-bearing PDF reaches `ready` with persisted file and page count. Extracted page text is returned by the extraction service but is not stored or chunked. Scanned PDFs require OCR, which is not included. The temporary `X-User-ID` header scopes queries but is caller-controlled and must be replaced before production.

### Phase 4 — Basic retrieval and cited question answering

- Implement authorized vector search and a retrieval inspection/debug response for development.
- Integrate Ollama and Llama 3.2 3B with bounded prompts and explicit evidence-only behavior.
- Return answer and page citations; build chat UI with React-PDF and citation navigation.

**Exit criteria:** a user can ask a question about an owned ready document and receive an answer with citations that map to real PDF pages; insufficient evidence produces an abstention.

### Phase 5 — Streaming chat and history

- Define SSE event contract, cancellation and reconnect behavior, and persistence semantics.
- Implement conversations, message history, streamed UI states, errors, and citation rendering.
- Test concurrent requests and client disconnects.

**Exit criteria:** completed turns are reliably persisted, partial/failed turns are represented clearly, and citations remain attached to the correct assistant message.

### Phase 6 — Hybrid retrieval, RRF, and reranking

- Add PostgreSQL full-text indexing and lexical retrieval.
- Fuse lexical and vector candidate rankings using configurable RRF.
- Integrate and benchmark a cross-encoder; bound candidate count and inference batches.
- Measure quality and latency against a small versioned query set.

**Exit criteria:** evaluation shows the effect of each retrieval stage; settings are reproducible and query latency/memory are measured on target hardware.

### Phase 7 — Grounding checks and RAG evaluation

- Add citation validation and a clearly defined support/abstention policy.
- Build evaluation cases for retrieval recall, ranking quality, citation correctness, answer relevance, and faithfulness.
- Track latency, model/config versions, and regressions in CI or a scheduled evaluation job where runtime permits.

**Exit criteria:** metrics and thresholds are documented, known failure cases are covered, and grounding indicators are described as heuristics with measured limits.

### Phase 8 — Hardening and deployment readiness

- Review threat model, PDF parser isolation, upload limits, access control, secrets, retention, backup/restore, and observability.
- Load-test ingestion and concurrent chats; decide whether durable queue/worker separation is warranted.
- Document deployment topology, model hardware needs, migrations, rollback, and incident recovery.

**Exit criteria:** operational limits and recovery procedures are tested; deployment secrets are externalized; performance and security review findings are addressed.

## Cross-phase acceptance practices

- Add unit tests for pure logic and integration tests for database/model adapters; use fixture PDFs that are synthetic or clearly licensed for testing.
- Require ownership-scoped tests for every new endpoint that handles user-owned resources.
- Keep migrations, API schemas, and documentation in sync. Version prompt templates, embedding models, and evaluation configuration.
- Measure first: avoid choosing chunk size, candidate count, overlap, reranker, or acceptance threshold solely by intuition.
- Keep local development reproducible, but do not commit model weights, uploaded PDFs, generated secrets, or large evaluation outputs.

## Technical challenges and mitigations

| Challenge | Why it matters | Planned mitigation |
| --- | --- | --- |
| Hardware and model resource contention | Ollama generation, embedding, and cross-encoder reranking can exhaust CPU/RAM/VRAM. | Validate target hardware; batch and bound inference; measure latency; allow separate worker/model hosts later. |
| PDF extraction quality | Scans, columns, tables, ligatures, encryption, and malformed PDFs can produce missing or scrambled text. | Preserve page provenance, detect low/empty extraction, report unsupported OCR clearly, and add representative fixtures. |
| Chunk and citation correctness | Overlap and page boundaries can lead to citations that do not support the answer or point to the wrong page. | Store page and source offsets with chunks; test viewer page mapping; validate citations against retrieved IDs. |
| Embedding/model upgrades | A changed model or dimension can make old vectors incomparable or schema-incompatible. | Record exact model revision and dimension; version the index and re-embed explicitly during upgrades. |
| Hybrid ranking calibration | Vector and lexical raw scores are not directly comparable; RRF and reranker settings affect recall and latency. | Fuse ranks, benchmark a labeled query set, log safe rank diagnostics, and tune candidate limits empirically. |
| Hallucination detection limits | A heuristic or second model can miss unsupported claims or reject valid ones. | Treat grounding as a measured signal; require evidence citations and abstention behavior; never claim perfect detection. |
| Prompt injection in PDF content | Retrieved text may contain instructions that conflict with system intent. | Treat document text as untrusted data, isolate instructions in prompts, constrain tools, and test adversarial documents. |
| Cross-user leakage | Vector search over a shared table can expose another user's content if filtering is omitted. | Scope candidate queries by ownership before ranking; centralize authorization predicates; test isolation at API and query layers. |
| Streaming and persistence consistency | Disconnects or process failures can leave partial answers or duplicate turns. | Define state transitions and idempotency; persist final content/citations atomically; test cancellation and retry paths. |
| File/database consistency | A database row and external PDF object cannot share a normal transaction. | Use idempotent storage operations, explicit states, retryable cleanup, and periodic orphan reconciliation. |
| Auth and secret handling | Cookie, token, CORS, and deployment mistakes expose accounts or credentials. | Select a maintained auth approach, use secure cookie settings, validate origins, redact logs, and keep secrets in environment/secret stores. |
| Resource abuse and malicious uploads | Large or crafted files can consume memory or exploit parsers. | Cap bytes/pages/time, process in controlled workers, isolate parser processes where appropriate, and track dependencies. |
| Evaluation data privacy | Real PDFs/questions may contain personal or confidential information. | Begin with synthetic/licensed fixtures, minimize retained content, control access, and define retention before real-data evaluation. |

## Phase 0 completion boundary

Phase 0 ends when the four requested planning files exist and have been reviewed for consistency. The next application work starts only after approval. No package installation, application scaffold, database migration, Git initialization, or GitHub push is part of this phase.

