# Handover AI backend

This is a fresh FastAPI application for the agreed Handover AI workflow. Use the root Windows setup guide to install it. The original backend database is **not** automatically migrated: initialize a new PostgreSQL database and keep the original files/database as a backup.

## Run from this directory

After creating the virtual environment and `.env` through setup:

```powershell
.\.venv\Scripts\python.exe -m app.bootstrap --demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Omit `--demo` to create a real initial company and administrator interactively. Do not run demo seeding against a real workspace. Bootstrap preserves existing data/passwords and will not mix demo data into a nonempty database. `--init-only` creates the fresh schema without accounts.

Use **one application worker** for the local desktop installation. Background transcription runs inside that worker. If it stops during transcription, the next startup marks that recording as failed so the user can retry it. Audio and the database record remain available. Heavy background work is deliberately not a separate Redis/Celery service in this local project.

The API is at `/api`; interactive endpoint documentation is at `/docs`. The built React application is served at `/` when `frontend/dist/` exists. No source uploads are publicly mounted or exposed by static URLs.

## How the main rules work

Employee uploads create a document and its first version immediately. An employee replacement creates a `DocumentRequest` containing proposed content; the document's current version does not change. An assigned PM reviews the request. Approval applies the new version or soft deletion in the same SQL transaction as the request status, activity entry and notifications. Rejection leaves the current document unchanged.

A request stores the document's base version. PM replacements make pending requests stale. Conditional SQL updates and a unique pending-request index prevent two reviews from applying the same change twice. Superseded file bytes and version metadata are retained for history. Deleted documents have no preview access and are omitted from the current knowledge source list.

The SQL database is authoritative for knowledge visibility. Every question builds a list containing only current nondeleted documents and approved meetings from the authorized project. The local AI service checks vector results against this list before building its prompt. After generation the API rechecks membership, session version and current source versions before saving an answer. Summary generation additionally rechecks that the user is still a PM and the project is still writable.

Indexing failures do not discard uploaded documents. The source text is stored in SQL for preview; the version is marked `failed` with an explanation and a PM can retry indexing. AI requests return a clear error if their local models are unavailable. Test adapters are defined only in `tests/`, never in runtime services.

## Source layout

| File or directory | Responsibility |
| --- | --- |
| `app/config.py` | Validated configuration; secrets and local data paths |
| `app/database.py`, `app/models.py` | SQLAlchemy sessions, schema and constraints |
| `app/security.py` | Argon2 passwords, expiring JWT sessions, login throttling |
| `app/common.py` | Company/project authorization, file storage and source selection |
| `app/views.py`, `app/schemas.py` | Explicit response fields and validated request bodies |
| `app/routers/accounts.py`, `projects.py` | Accounts, roles, project membership |
| `app/routers/documents.py` | Uploads, immutable versions and PM approval queue |
| `app/routers/meetings.py` | Audio processing, draft review and approval |
| `app/routers/knowledge.py` | Private conversations, cited answers and handover summaries |
| `app/routers/overview.py` | Dashboard, scoped audit activity and notifications |
| `app/services/` | Local extraction, retrieval, model preparation and speech processing |
| `app/bootstrap.py` | Initial schema, administrator and optional sample data |

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

By default the HTTP tests use an isolated temporary SQLite database. To verify PostgreSQL, set `TEST_DATABASE_URL` to a newly created, disposable PostgreSQL database whose name contains `test` or `qa`. **Its tables are dropped and recreated by the test fixture. Never point tests at your real database.**

Tests cover approval and ownership rules, company/project isolation, stale and concurrent approval decisions, deletion visibility, private chat history, password/session revocation, meeting publication, summaries, archive behavior, parser validation, and retrieval source checks. The root `docs/TEST_REPORT.md` records the checks actually executed for this delivery.

## Operational boundaries

The database, original uploads, Chroma index and model cache are separate resources. Back up the PostgreSQL database **and** the configured `DATA_DIR`; stop the application while making a local filesystem copy. A Chroma index can be rebuilt from the authoritative documents/approved meeting text. This release has no cloud API key, public registration, original-file download endpoint, hard-delete endpoint, SMTP dependency or Docker requirement.

The server defaults to loopback for this desktop application. A shared network deployment needs its own HTTPS/reverse-proxy configuration, durable job scheduling and operational review. Do not expose the local development server directly to the public internet.
