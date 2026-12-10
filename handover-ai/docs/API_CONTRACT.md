# Handover AI implementation contract

This is the shared contract for this rebuild. All JSON API paths start with `/api`.
IDs are integers. Dates are UTC ISO strings. Error responses use FastAPI `detail`.
Bearer authentication. Login returns `access_token`, `token_type`, and `user`.
User: `{id, username, full_name, role: admin|pm|employee, company_id, company_name, is_active}`.
The frontend stores the access token in sessionStorage and clears it on logout/401.
The server validates the live user, company and project membership on every operation.

## Scope and permissions

- Each company is isolated. Admin sees their company's projects/users; other roles see assigned projects.
- Admin provisions users and projects; PM can create projects (and becomes a member) and manage members of assigned projects.
- Admin is an administrator/viewer, not a document editor or a document-request approver.
- Employee can upload a new document in an assigned project. They may request replacement/deletion of their own document.
- Employee replacement/deletion is never applied until an assigned PM approves it.
- PM can upload and replace project documents directly, and approve/reject employee requests. No direct PM deletion endpoint.
- Requests use the submitted base revision; approval after an intervening update must fail as stale (409). One pending request per document.
- Deletion is soft deletion; deleted files and superseded versions are excluded from RAG. Version history is retained.
- Approved meeting text only enters RAG. Pending document changes and draft meetings/summaries never enter RAG.
- AI operations use real local adapters. Unavailable dependencies/models return a clear error, never a fabricated demo answer.

## Auth and setup

- `GET /health` -> `{status, database, ai: {ollama, model, embeddings, whisper}, version}`. Core health survives missing AI.
- `POST /auth/login` JSON `{username,password}` -> token and user. Username is globally unique to keep company selection simple.
- `GET /auth/me` -> User.
- `POST /auth/password` `{current_password,new_password}` -> message (invalidates other existing tokens; frontend logs out).
- Bootstrap CLI creates first company/admin; explicit `--demo` seeds users/projects/files with clearly documented demo credentials.

## Projects and users

- `GET /projects` -> Project[]; Project `{id,code,name,description,status,created_at,member_count,document_count}`.
- `POST /projects` `{code,name,description}` -> Project (Admin or PM).
- `PATCH /projects/{id}` `{name?,description?,status?:active|archived}` -> Project. Archived project content is read-only.
- `GET /projects/{id}/members` -> User[].
- `GET /users/directory` -> `{id,username,full_name,role,is_active}[]` for same-company PM/Admin member assignment; employee forbidden.
- `POST /projects/{id}/members` `{user_id}`; `DELETE /projects/{id}/members/{user_id}`.
- `GET /users` -> User[]; `POST /users` `{username,full_name,password,role}` (Admin).
- `PATCH /users/{id}` `{full_name?,is_active?,role?,password?}` (Admin); protect last active admin/self-deactivation.

## Documents

- `GET /projects/{id}/documents` -> Document[]; `{id,project_id,name,created_by,uploaded_by,created_at,current_version,index_status,index_error,is_deleted,pending_request_id}`.
- `POST /projects/{id}/documents` multipart `file` -> Document. PDF/DOCX/XLSX/TXT, 25 MB max, no empty/extraction-free uploads.
- `GET /documents/{id}` -> Document plus `versions`: `{id,version,original_name,reason,uploaded_by,created_at,is_current,index_status}`[].
- `GET /documents/{id}/versions/{version}/preview` -> `{name,version,sections:[{text,locator}]}`. Plain text preview for every accepted type. No public file URLs.
- `POST /documents/{id}/replace` multipart `file,reason,base_version` -> updated Document (PM only).
- `POST /documents/{id}/reindex` -> Document (PM only). Failure to index must not lose the uploaded file; state/error is visible and retryable.
- `POST /documents/{id}/requests` multipart `kind:update|delete,reason,base_version,file?` -> Request (employee owner).
- `GET /requests?project_id=&status=` -> Request[] scoped to company, assigned projects; employee own requests only.
- Request `{id,project_id,project_name,document_id,document_name,kind,reason,base_version,status:pending|approved|rejected|cancelled|stale,requested_by,requester_name,created_at,reviewed_at,reviewer_name,review_note}`.
- `GET /requests/{id}/preview` -> proposed file sections (PM or requester); pending data never in RAG.
- `POST /requests/{id}/review` `{decision:approve|reject,note}` -> Request (assigned PM).
- `POST /requests/{id}/cancel` -> Request (requester, pending only).

## Meetings

- `GET /projects/{id}/meetings` -> Meeting[].
- `POST /projects/{id}/meetings` multipart `title,file` audio (wav/mp3/m4a/ogg/webm/flac, max 100 MB), employee or PM.
- `GET /meetings/{id}` -> `{id,project_id,title,status:uploaded|processing|draft|approved|failed,created_by,uploader_name,created_at,transcript,items:[{kind:decision|task|risk,text,owner,due_date}],error}`.
- `POST /meetings/{id}/process` -> Meeting, background local transcription/extraction; uploader or assigned PM; reject double processing. Failed jobs retryable.
- `PATCH /meetings/{id}` `{title?,transcript?,items?}` -> Meeting, assigned PM, draft/failed/uploaded only.
- `POST /meetings/{id}/approve` -> Meeting, assigned PM, draft+nonempty transcript. Publish approved text only.

## Chat and summaries

- `GET /projects/{id}/chats` -> `{id,title,created_at}[]` owned by current user.
- `POST /projects/{id}/chats` `{title?:string}` -> Chat.
- `GET /chats/{id}` -> Chat plus messages `{id,role:user|assistant,content,created_at,citations: Citation[]}`.
- `POST /chats/{id}/messages` `{content}` -> assistant message; server persists both messages only when answer succeeds.
- Citation `{source_type:document|meeting,source_id,revision,title,locator,excerpt}`. Only current accessible sources; open document preview or meeting.
- `DELETE /chats/{id}` -> message; own chat only.
- `GET /projects/{id}/summaries` -> Summary[], employee sees published only; PM/Admin draft and published.
- `POST /projects/{id}/summaries/generate` `{title}` -> draft Summary (PM, real AI).
- `POST /projects/{id}/summaries` `{title,content}` -> manual draft (PM).
- `PATCH /summaries/{id}` `{title?,content?,status?:draft|published}` -> Summary (assigned PM).
- Summary `{id,project_id,title,content,status,created_by,author_name,created_at,updated_at,citations}`.

## Activity, notifications, dashboard

- `GET /dashboard` -> `{project_count,document_count,pending_requests,meeting_count,recent_activity: Activity[],recent_documents: Document[]}`.
- `GET /activity?project_id=&limit=50` -> `{id,action,actor_name,project_id,project_name,details,created_at}[]` scoped project access; Admin company-wide.
- `GET /notifications` -> `{id,title,message,is_read,created_at,project_id,request_id?}[]` current user only.
- `POST /notifications/{id}/read`; `POST /notifications/read-all`.

## AI module boundary (root owns backend/app/services/)

Backend imports `from app.services.ai import AIError, get_ai` and `from app.services.extraction import extract_document`.
`extract_document(path: Path) -> list[dict]`: each `{text: str, locator: str}`; raises ValueError for invalid/empty/unsupported files. Pure extraction, no model downloads.
`get_ai()` returns singleton implementing:
- `health() -> dict` (no automatic model download).
- `index_source(source: dict) -> None`.
- `answer(question: str, sources: list[dict], history: list[dict]) -> dict` with `{answer, citations, indexed_sources}`. The internal `indexed_sources` list contains `{source_type,source_id,revision}` for sources successfully indexed before the answer; the API uses it to refresh SQL readiness and does not expose it as part of a message.
- `summarize(sources: list[dict]) -> dict` with `{content,citations}`.
- `transcribe(path: Path) -> str`.
- `extract_items(transcript: str) -> list[dict]` with `{kind,text,owner,due_date}`.
Source dict `{company_id,project_id,source_type,source_id,revision,title,sections:[{text,locator}]}`.
Only SQL-validated current document versions and approved meetings may be passed as `sources`. This list is the allow-list and authority; Chroma results MUST be rechecked against it before sending context to the model. `index_source` may be retried idempotently; source key includes company/project/type/id/revision. The service can index missing authorized sources lazily. Old vectors can remain but are never used if not on allow-list.
Backend stores extracted sections in SQL JSON so preview works even if AI is unavailable. Upload succeeds with `index_status=pending|failed` and visible warning if model/index unavailable. Never silently pretend indexed.
AIError has safe text and should be translated to HTTP 503. Injection from source text must never override system instructions. No external code execution.

## Runtime paths

Repo root `handover-ai/`; backend cwd `backend/`, package `app.main:app`. `.env` is `backend/.env`.
Config keys `DATABASE_URL`, `SECRET_KEY`, `DATA_DIR`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `EMBEDDING_MODEL`, `WHISPER_MODEL`, `CORS_ORIGINS`.
Default production/dev database PostgreSQL; SQLite allowed only explicit quick-start/test mode. No Docker files.
Frontend `frontend/` using React, TypeScript, Vite, React Router hash routing. `/api` Vite proxy to `http://127.0.0.1:8000`; production FastAPI serves `frontend/dist` at `/` if present. Electron loads `http://127.0.0.1:8000` with sandbox, context isolation and no Node integration. No API secrets in renderer.
Backend bootstrap command `python -m app.bootstrap [--demo]`; setup creates `.env` with cryptographic secret, DB initialization via SQLAlchemy create_all in bootstrap (fresh schema; do not reuse original DB).
Backend tests `python -m pytest`; frontend `npm run build`. Windows scripts and root README owned by release agent; backend requirements/env owned by backend agent; frontend package owned by frontend agent; root owns AI services and integration tests.
