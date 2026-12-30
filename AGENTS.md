# DocMind Project Instructions

These instructions apply to all work in this repository. The repository began this planning task with no tracked application files; follow the architecture and data model in `docs/` as the intended direction, and update those documents when a deliberate design change is made.

## General

- Keep the frontend in `frontend/` and backend in `backend/`; maintain a clear API boundary between them.
- Use TypeScript for frontend code and Python 3.12 for backend code.
- Prefer small modules with explicit responsibilities. Keep HTTP route handlers thin and put business logic in services.
- Do not add dependencies without a concrete need. Pin compatible versions and document model/runtime requirements.
- Do not initialize Git again, rewrite history, or push to a remote unless the user explicitly asks.
- Do not delete or overwrite existing user code. Inspect a file before editing and make focused changes.

## Security and privacy

- Never commit API keys, passwords, access tokens, private PDFs, model weights, or real user data. Use environment configuration and maintain a secret-free `.env.example`.
- Do not print or expose secret values while inspecting configuration or Git remotes.
- Treat uploaded PDFs and extracted text as untrusted input. Enforce file size/type limits and never use a client filename as a filesystem path.
- Enforce user ownership on every document, conversation, message, and citation access in backend queries. UUIDs are not authorization.
- Keep files in private storage, outside the public frontend directory. Do not log full document content, prompts, credentials, or sensitive answers by default.
- Use a maintained authentication and password-hashing implementation; do not design custom cryptography.

## Backend and data

- Use PostgreSQL as the source of truth and Alembic migrations for schema changes. Never edit a deployed schema outside a migration.
- Keep vector dimension and embedding model identity aligned with the configured Sentence Transformers model. Model changes require an explicit migration/re-embedding plan.
- Preserve PDF page provenance and source offsets through extraction and chunking so citations can be validated.
- Scope vector and lexical retrieval to authorized documents before ranking. Bound upload, chunk, retrieval, reranking, and generation work.
- Define and preserve explicit ingestion and message state transitions; make retries and storage cleanup idempotent.
- Keep Ollama and database access on the backend side of the application boundary.

## Frontend

- Use accessible semantic controls and provide loading, empty, error, and cancellation states.
- Keep API payloads runtime-validated at the boundary. Do not trust TypeScript types as runtime validation.
- Parse SSE events by their documented event type; handle disconnects and errors without showing internal traces.
- Map citations to validated one-based PDF page numbers and test viewer navigation against those values.

## Validation and documentation

- Add or update focused tests when implementing behavior, especially ownership isolation, citation mapping, and ingestion failure paths.
- Keep frontend/backend dependency manifests, migrations, API schemas, and architecture documentation consistent.
- Use synthetic or clearly licensed documents in tests and evaluation fixtures.
- Report which checks were run and any limitations. Do not claim a test or build passed unless it was actually run.

