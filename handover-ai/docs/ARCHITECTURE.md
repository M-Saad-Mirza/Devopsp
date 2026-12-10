# Architecture and design explanation

## One application, three responsibilities

The React interface displays projects and collects user actions. FastAPI checks the signed-in user, company, project membership, role, and current state before doing the work. Local processing services extract text, create embeddings, transcribe audio, and call the language model.

```mermaid
flowchart TD
    UI["React interface in browser or Electron"] --> API["FastAPI: permissions and workflows"]
    API --> SQL["PostgreSQL: records and history"]
    API --> Files["Local uploaded files"]
    API --> AI["Local processing services"]
    AI --> Search["LlamaIndex and Chroma retrieval"]
    AI --> LLM["Ollama language model"]
    AI --> Speech["faster-whisper transcription"]
```

The default launcher serves the built React frontend from FastAPI on `127.0.0.1:8000`. Electron loads that local address. During UI development, Vite runs separately and proxies `/api` to the backend.

## How to find the implementation

| File or folder | Responsibility |
| --- | --- |
| `backend/app/main.py` | Application startup, middleware, router registration, health, static UI serving. |
| `backend/app/config.py` | Environment settings and local paths. |
| `backend/app/database.py` | SQLAlchemy engine/session and database helpers. |
| `backend/app/models.py` | Relational entities and constraints. |
| `backend/app/security.py` | Passwords, session tokens, current-user checks. |
| `backend/app/common.py` | Project/document access, uploads, activity, notifications, current RAG sources. |
| `backend/app/routers/` | Authentication, projects, users, documents/requests, meetings, chat, summaries. |
| `backend/app/services/extraction.py` | Read PDF, DOCX, XLSX, and TXT into text sections with locators. |
| `backend/app/services/ai.py` | Local embeddings, vector retrieval, local generation, transcription, item extraction. |
| `backend/app/services/prepare_models.py` | Explicit preparation of local model caches. |
| `frontend/src/` | Connected React screens and UI state. |
| `desktop/main.cjs` | Restricted Electron window that opens only the local application. |

The API schema at `/docs` is generated from the running backend. Exported [OpenAPI JSON](openapi.json) and the exact [PostgreSQL schema](schema.postgresql.sql) are included for review. [API_CONTRACT.md](API_CONTRACT.md) describes the integration boundary in plain text; the running OpenAPI schema is authoritative for request fields and validation.

## Stored entities

The schema uses a separate company record and project memberships. It does not treat an employee login ID as the company.

| Entity | Why it exists |
| --- | --- |
| Company | Tenant boundary for users and projects. |
| User | Login, password hash, role, company, active status, token invalidation version. |
| Project | Named workspace with a code, company, and active/archived state. |
| ProjectMember | Grants a user access to a project. |
| Document | Logical project file, owner, current-version reference, and deletion state. |
| DocumentVersion | Uploaded bytes reference, extracted sections, version number, reason, and index state. |
| DocumentRequest | Proposed employee replacement/deletion, base version, status, and review record. |
| Meeting | Audio reference, transcript, reviewed extracted items, processing/approval/index state. |
| Chat | A user's conversation in one project. |
| ChatMessage | Question or answer with saved citation data. |
| Summary | Editable handover draft or published content with attribution. |
| Activity | Who performed a significant action and in which project/company. |
| Notification | An in-app message for one recipient. |

Extracted sections, task/decision lists, and citation lists are structured JSON attached to their parent records. They do not each require a separate table for this evaluation-scale application. Chroma stores vectors; the relational database remains the authority for whether a source is currently allowed.

## Document replacement and deletion

An employee owns a logical document they uploaded. A proposed update stores new file content separately and records the current version number as its `base_version`. It does not change the approved document. The assigned PM reviews the proposal.

```mermaid
stateDiagram-v2
    [*] --> Pending: Employee submits request
    Pending --> Approved: PM approves current base version
    Pending --> Rejected: PM rejects with note
    Pending --> Cancelled: Employee cancels
    Pending --> Stale: Base version is no longer current
    Approved --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Stale --> [*]
```

Approving an update activates a new version and keeps the previous version in history. Approving deletion marks the document deleted and removes it from active knowledge. A direct PM replacement also creates a new version; it does not edit stored historical bytes. The schema/transaction checks stop a second review or an old request from replacing a newer version.

Deleting is a workflow action, not permanent data erasure. Backup retention and permanent removal are separate administrative concerns and are not exposed as casual application buttons.

## Retrieval and citations

1. The API verifies the live user and project access.
2. It selects current, non-deleted document versions and approved meeting content from SQL.
3. This selected source list becomes the allow-list for retrieval.
4. The AI service embeds the question and retrieves text for those allowed source keys.
5. Retrieved identifiers are checked against the allowed sources before any text is sent to Ollama.
6. The model is asked to answer from the supplied evidence. The response includes citations pointing to the actual source metadata and excerpts.
7. The API checks access/source state again before storing and returning the answer, so a long-running generation does not silently bypass an intervening permission or version change.

The source key includes company, project, source type, source ID, and revision. Pending employee files, draft meetings, deleted documents, and superseded revisions are excluded even when an old vector still exists on disk. Indexing state is visible. A failed index operation does not erase the upload; it can be retried after the local model/service problem is fixed.

Historical chat text records what was answered at that time. Opening current source content still requires current authorization. A source-grounded answer can nevertheless contain an AI error; citation and answer quality require evaluation.

Handover generation reads all current allowed source sections rather than selecting only the top question matches. One generation is bounded to 100,000 text characters and 500 sections. Larger source sets are rejected explicitly so the interface cannot present an incomplete, silently truncated handover as complete. The PM may use a manual brief or divide the material into smaller project workspaces.

## Meeting processing

An audio upload creates a meeting record before transcription starts. Processing runs as a background task in the one local API process and exposes `uploaded`, `processing`, `draft`, `approved`, or `failed` state. Transcription produces text with segment time markers. The local language model proposes decisions, tasks, owners, and due dates. The PM reviews and corrects the text/items before approval.

Only approved meeting text becomes searchable knowledge. Failure is persisted with a safe error message and may be retried. This is a local background workflow, not a distributed job queue. The supplied runtime therefore uses one Uvicorn worker; scaling this work across machines would require durable job coordination.

## Authentication and desktop restrictions

The frontend receives a bearer token after login and keeps it in `sessionStorage`. It clears the session on sign-out or an authorization failure. Tokens do not replace the live database check: inactive users, changed sessions, tenant boundaries, and project membership are checked on the server.

Electron uses context isolation and sandboxing with Node integration disabled. The renderer has no preload bridge for filesystem/process access. New windows, navigation away from the local application, permission grants, and downloads are denied. The desktop package does not contain the server's signing key or database password.

These choices follow Electron's [security guidance](https://www.electronjs.org/docs/latest/tutorial/security) and [context-isolation documentation](https://www.electronjs.org/docs/latest/tutorial/context-isolation). They reduce the desktop window's privileges; they do not replace backend permission checks.

## Operational boundaries

The intended launch is a local machine with PostgreSQL, uploaded files, Chroma, Ollama, and local model caches. The app does not require paid model APIs or Docker. PostgreSQL is the default; SQLite is an explicitly selected quick-start/test mode.

Core application functions are available without loaded AI models. AI requests return clear unavailable errors when the real dependencies or caches are missing. This behavior is intentional: the application does not display fabricated outputs to make a disconnected demo appear successful.

This is a fresh-schema rebuild. Initial bootstrap creates the schema; it is not a migration system for the original database. Preserve backups before changing schema or data. The setup guide describes the required combined database/file backup.
