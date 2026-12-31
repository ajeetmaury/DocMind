# DocMind Architecture

## Repository baseline

Phase 1 provides a minimal FastAPI application, environment-based application name/CORS settings, a liveness endpoint, and health tests. Phase 2 adds synchronous SQLAlchemy 2.x persistence, PostgreSQL/pgvector via Docker Compose, and Alembic. Phase 3 adds document upload, private local storage, and synchronous page text extraction. Authentication, chunking, embedding, and RAG remain unimplemented.

No secrets or credentials belong in this document.

## Goals and design choices

Build a maintainable PDF question-answering system that can ingest, search, and cite user-owned documents, and can stream grounded answers with page references. Begin as a **modular monolith**: one Next.js application, one FastAPI service, one PostgreSQL database, and one local Ollama runtime. Keep module boundaries explicit so ingestion workers or model-serving components can be separated later if operational load requires it.

### Logical components

```text
Browser
  | HTTPS, JSON, multipart upload, SSE
  v
Next.js (TypeScript, Tailwind, React-PDF)
  | authenticated API calls
  v
FastAPI (Python)
  |-- auth and ownership checks
  |-- document and chat APIs
  |-- ingestion orchestration: PyMuPDF -> chunks -> embeddings
  |-- retrieval: vector + PostgreSQL full-text -> RRF -> reranker
  |-- answer generation and streaming
  |-- evaluation and grounding checks
  |       |                         |
  |       v                         v
  |  PostgreSQL + pgvector       Ollama (Llama 3.2 3B)
  |  metadata, text, vectors     local model inference
  |
  +-- private document storage (local volume in development;
      private object storage adapter in a deployed environment)
```

The browser talks only to the application API. The backend owns database access, model calls, file access, retrieval, and authorization. Ollama should be reachable only by the backend or trusted development network, not directly by a browser.

## Suggested repository layout

```text
DocMind/
├── AGENTS.md
├── README.md
├── .gitignore
├── .env.example
├── docker-compose.yml
├── docs/
│   ├── architecture.md
│   ├── database-design.md
│   └── development-roadmap.md
├── frontend/
│   ├── package.json
│   ├── next.config.ts
│   ├── tsconfig.json
│   ├── postcss.config.mjs
│   ├── src/
│   │   ├── app/
│   │   │   ├── (auth)/login/page.tsx
│   │   │   ├── (app)/layout.tsx
│   │   │   ├── (app)/documents/page.tsx
│   │   │   ├── (app)/documents/[documentId]/page.tsx
│   │   │   ├── (app)/chat/[conversationId]/page.tsx
│   │   │   ├── layout.tsx
│   │   │   └── globals.css
│   │   ├── components/
│   │   │   ├── documents/ (upload, list, status)
│   │   │   ├── pdf/ (viewer, page navigation, citation focus)
│   │   │   ├── chat/ (transcript, composer, streamed answer)
│   │   │   └── ui/ (shared accessible controls)
│   │   ├── features/ (auth, documents, chat, citations)
│   │   ├── lib/ (API client, schemas, stream parser)
│   │   └── types/
│   └── public/
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/ (routers and request/response schemas)
│   │   ├── core/ (settings, logging, security, errors)
│   │   ├── db/ (session, base, models, repositories)
│   │   ├── services/
│   │   │   ├── documents/ (storage, extraction, chunking, ingestion)
│   │   │   ├── embeddings/ (model adapter)
│   │   │   ├── retrieval/ (vector, lexical, fusion, reranking)
│   │   │   ├── generation/ (Ollama adapter, prompts, streaming)
│   │   │   ├── grounding/ (citation and support checks)
│   │   │   └── evaluation/
│   │   └── workers/ (ingestion job entry points)
│   └── tests/ (unit, integration, API)
├── evals/ (versioned evaluation cases and score reports; no private PDFs)
└── .github/workflows/ci.yml
```

This is a target layout, not a claim that these files already exist. Keep router functions thin; put business rules in services and persistence queries in repositories. Avoid importing database or model clients from UI components.

### Phase 3 document API and storage

The backend exposes document operations at `/api/v1/documents` and temporary unversioned aliases. Local development stores opaque UUID `.pdf` keys under `DOCMIND_DOCUMENT_STORAGE_DIR`, outside the frontend. Uploads are streamed to disk under `DOCMIND_MAX_UPLOAD_BYTES`, checked for a `.pdf` extension, PDF MIME type, and `%PDF-` signature, then opened with PyMuPDF. Extraction is synchronous; a document is saved as `ready` only when at least one page contains extractable text. Scanned PDFs are rejected as having no extractable text because OCR is not part of Phase 3.

Authentication is not implemented. For temporary development, document endpoints require `X-User-ID` and scope every database query by that UUID. This is not authentication: callers can claim another user's UUID. Do not deploy this API with real user data before replacing this header with an authenticated principal.

Example request (PowerShell/Postman form-data):

```http
POST /api/v1/documents HTTP/1.1
X-User-ID: 6d157071-8514-4cbc-8e69-3f35cde54f22
Content-Type: multipart/form-data

file: [select a PDF]
```

Successful response (`201 Created`):

```json
{
  "id": "57c20b77-10ce-43ad-9d7e-f24f98212a64",
  "original_filename": "report.pdf",
  "size_bytes": 82314,
  "sha256": "<64 lowercase hexadecimal characters>",
  "page_count": 4,
  "status": "ready",
  "created_at": "2026-12-31T10:00:00Z"
}
```

Use `GET /api/v1/documents` to list, `GET /api/v1/documents/{id}` to inspect, and `DELETE /api/v1/documents/{id}` to delete. Set the same `X-User-ID` header on each request. Swagger is available at `/docs`; use its **Authorize**-style header facility only if configured, otherwise supply the header with Postman or curl. Expected client errors include 413 for oversize, 415 for type/signature mismatch, 422 for empty/corrupt/no-text PDFs, and 409 for an owner-scoped duplicate.

## Responsibilities of important files

| File or area | Responsibility |
| --- | --- |
| `AGENTS.md` | Repository-wide implementation, security, and workflow conventions. |
| `.env.example` | Names and safe local examples for configuration; never actual credentials. |
| `docker-compose.yml` | Reproducible local PostgreSQL/pgvector, Ollama, and app services with persistent development volumes. |
| `frontend/src/app/**` | Route composition, layouts, and page-level loading/error states. |
| `frontend/src/components/pdf/` | PDF rendering and mapping a citation page to the visible PDF page. |
| `frontend/src/lib/api-client.ts` (planned) | Typed API calls, common error handling, and auth token/cookie behavior. |
| `frontend/src/lib/stream-parser.ts` (planned) | Parse SSE events and safely update streamed chat state. |
| `backend/app/main.py` | Create FastAPI app, configure lifespan, middleware, and router registration. |
| `backend/app/config.py` | Validate/load environment-based settings; do not hardcode secrets. |
| `backend/app/db.py` and `backend/app/models.py` | Synchronous SQLAlchemy engine/session dependency and ORM mappings. |
| `backend/alembic/versions/` | Reviewed, versioned schema changes; enable pgvector before vector columns. |
| `backend/app/services/documents/` | Validate/store PDFs, extract page text, chunk with source offsets, and run ingestion. |
| `backend/app/services/retrieval/` | Candidate search, rank fusion, and reranking with traceable scores. |
| `backend/app/services/generation/` | Ollama request/response adapter, prompt assembly, cancellation, and stream events. |
| `backend/app/services/grounding/` | Validate citation references and apply explicit support/abstention policy. |
| `backend/app/services/evaluation/` and `evals/` | Reproducible retrieval and answer-quality measurements on controlled fixtures. |
| `.github/workflows/ci.yml` | Formatting, static checks, and automated tests; no secrets in pull-request logs. |

## API and communication

Use a versioned `/api/v1` namespace. Initial endpoint shapes:

| Method and path | Purpose |
| --- | --- |
| `POST /api/v1/documents` | Upload one PDF and create an ingestion job; return document and job IDs. |
| `GET /api/v1/documents` | List the caller's documents and processing states. |
| `GET /api/v1/documents/{id}` | Read owned document metadata and ingestion state. |
| `DELETE /api/v1/documents/{id}` | Delete an owned document and its derived data. |
| `POST /api/v1/conversations` | Create a conversation. |
| `GET /api/v1/conversations` | List the caller's conversations. |
| `GET /api/v1/conversations/{id}/messages` | Load persisted conversation history. |
| `POST /api/v1/conversations/{id}/messages/stream` | Persist the user message, retrieve context, and stream answer events over SSE. |
| `GET /api/v1/health` | Liveness; keep dependency readiness checks separately scoped. |

All object reads and writes must enforce ownership in the backend query itself. Use JSON for ordinary API responses, multipart form data for PDFs, and Server-Sent Events (SSE) for one-way answer streaming. Define event types such as `status`, `token`, `citation`, `complete`, and `error`; persist the final assistant message and citation rows before sending `complete`. Handle disconnects and cancellation without leaving a conversation in an ambiguous state. Do not expose internal prompts, filesystem paths, or raw model errors to the browser.

## PDF ingestion and RAG workflow

1. **Upload and validate.** Authenticate the user; enforce size and request limits; verify PDF signature and parseability; assign an opaque storage key; store outside the public web root. Record checksum, byte size, and status. Never trust the submitted filename as a path.
2. **Extract by page.** PyMuPDF extracts text and page numbers. Normalize whitespace while preserving page boundaries and useful source offsets. Detect empty/scanned pages and report that OCR is not included in the initial scope.
3. **Chunk.** Split extracted text into bounded overlapping windows using token-aware or documented character-based rules. Keep page number and start/end offsets per chunk; avoid chunks that silently merge unrelated page locations.
4. **Embed.** Use `sentence-transformers` with `all-MiniLM-L6-v2` to produce 384-dimensional vectors. Batch work, store the model identifier, and make failed ingestion retryable. Create database vector dimensions and query settings to match the selected model.
5. **Retrieve.** Scope candidates to documents the caller may access. Run vector similarity and PostgreSQL full-text search in parallel. Apply Reciprocal Rank Fusion (RRF) to combine rankings, then use a cross-encoder to rerank a bounded candidate set. Return the best context chunks with page metadata and scores for diagnostics.
6. **Generate and stream.** Build a prompt from the question and selected excerpts, mark excerpts as untrusted evidence, ask the Ollama-hosted Llama 3.2 3B model to answer only from that evidence, and require references to supplied chunk IDs. Stream typed SSE events. If evidence is insufficient, return a clear abstention rather than inventing details.
7. **Validate and cite.** Check that citations reference retrieved chunks and valid pages; attach citations to the answer and store them. A support/grounding check can flag unsupported claims, but should be treated as a heuristic and evaluated rather than presented as proof that an answer is correct.
8. **Persist and evaluate.** Store the user and assistant turns, retrieval trace identifiers/scores where appropriate, latency, and model configuration without logging sensitive document contents unnecessarily. Evaluate retrieval recall/ranking and answer faithfulness against a versioned, permission-safe dataset.

## Technology and dependency plan

Exact versions should be selected and pinned during implementation after compatibility checks; no packages have been installed in Phase 0.

### Frontend

- Next.js and React with TypeScript for routing, server/client UI boundaries, and type-safe components.
- Tailwind CSS for consistent utility-based styling.
- `react-pdf` and its PDF.js worker for in-browser document viewing and citation navigation.
- A schema validator such as Zod for runtime validation of API payloads; a small typed `fetch` client is sufficient initially.
- Optional test tooling: Vitest/React Testing Library for UI behavior and Playwright for end-to-end flows, added when those phases begin.

### Backend

- FastAPI, Uvicorn, Pydantic Settings for HTTP APIs, validation, and runtime configuration.
- PyMuPDF (`pymupdf`) for PDF text extraction.
- `sentence-transformers`, PyTorch, and a compatible Transformers stack for local embedding and cross-encoder inference; verify CPU/GPU package compatibility before pinning.
- SQLAlchemy 2 async or sync (choose one consistently), psycopg 3, Alembic, and pgvector's Python integration for persistence and migrations.
- `httpx` for the Ollama HTTP API; do not add a second model framework without a demonstrated need.
- `python-multipart` for upload handling; `pydantic-settings` for environment configuration.
- Pytest, HTTPX test client, and coverage tooling for backend tests; Ruff for linting/formatting and optionally mypy for static checks.
- Authentication dependency to be selected during the auth phase. Prefer a maintained password-hashing implementation such as Argon2id and secure, HttpOnly cookie/session handling; avoid inventing cryptography.

### Infrastructure and engineering

- PostgreSQL with the pgvector extension; Docker Compose for reproducible local services; private volume/object storage for PDFs.
- Local database service uses `pgvector/pgvector:pg16`, a named persistent volume, environment-provided credentials, and a PostgreSQL readiness check. The backend uses `postgresql+psycopg` with synchronous SQLAlchemy sessions.
- Ollama with the explicitly configured `llama3.2:3b` model tag, subject to local hardware validation.
- GitHub Actions for dependency checks, lint/type checks, tests, and build verification. Store any future deployment credentials in GitHub secrets, never repository files.
- Pin dependencies and model identifiers, and record embedding model/dimension and prompt versions so existing vectors and evaluation results remain interpretable.

## Quality, privacy, and operations

- Treat uploaded PDFs and retrieved text as untrusted input: protect against prompt injection, malicious files, oversized inputs, and cross-user retrieval leaks.
- Enforce ownership in every document, conversation, message, and citation query. Add tests that prove another user cannot retrieve IDs they do not own.
- Set upload, extraction, chunk, retrieval, and generation limits. Expose ingestion states (`queued`, `processing`, `ready`, `failed`) and safe error messages.
- Use migrations as the only schema evolution path. Back up database and file storage together; document deletion and retention semantics.
- Log request IDs, timings, status transitions, and aggregate retrieval diagnostics. Redact credentials and avoid full prompt/PDF logging by default.
- Make CPU and memory needs explicit: embedding and reranking can compete with Ollama. Start with bounded batches and measure before adding a queue or separate workers.

