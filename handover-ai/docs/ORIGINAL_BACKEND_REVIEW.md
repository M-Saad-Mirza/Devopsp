# Review of the supplied backend

## Starting point

The supplied `FYP-Handover-AI-main.zip` contained a useful initial FastAPI backend: JWT login, users/projects/memberships, document upload/version records, basic audit entries, local LlamaIndex/Chroma/Ollama RAG, and PDF/DOCX/XLSX/TXT reading. It did not contain a working frontend folder, meeting processing, persisted chat conversations, handover summaries, or document-approval entities.

This rebuild keeps that overall project direction and replaces the incomplete workflow/schema with a coordinated backend and frontend. The original input archive is not modified. Its database should be retained separately.

## Findings and changes

| Area | Observed in supplied code | Rebuild decision |
| --- | --- | --- |
| Employee replacement | `POST /documents/{id}/replace` let an employee directly replace their own file. | Stage an employee request; apply only after PM approval. |
| Employee deletion | `DELETE /documents/{id}` directly soft-deleted an employee's own file. | Require the same review workflow and preserve a reason/outcome. |
| Admin document rights | Admin was included in upload/replace/delete manager helpers and had a download route. | Align with the agreed administrator/viewer role; no document mutation/approval controls. |
| Company isolation | `User.company_id` was a unique login identifier, not a company relationship; projects had no tenant. | Separate Company and User records and scope all access to a company and project membership. |
| Index consistency | New vectors were inserted, old vectors retired, then SQL committed. Partial failure could leave SQL and Chroma disagreeing. | Treat SQL current-source selection as authoritative, expose indexing state/retry, and recheck vectors against current sources. |
| Concurrent versions | Next version was computed from existing versions without a complete approval/base-version workflow. | Record the base version and use transaction/concurrency checks when applying a change. |
| Source safety | Retrieval filtered project/current metadata in Chroma but did not cross-check every result against live SQL source state. | Build an allowed-source set from SQL and validate retrieved identifiers before model context. |
| File paths | Storage paths included a project code and client filename; project-code/path validation needed strengthening. | Store uploads under generated server identifiers and validate supported content and limits. |
| Upload size/errors | Core file upload did not provide a complete bounded and recoverable processing workflow. | Limit document/audio sizes, validate extraction, retain saved valid uploads on index failure, and show status. |
| Citations | RAG returned names/locations but lacked a complete saved citation/viewer workflow. | Return typed source identifiers, revision, locator, and excerpt; connect frontend preview and history. |
| Meetings | No meeting/audio/transcript/review entities or endpoints. | Upload, local processing, structured items, PM review, approval, and approved-source search. |
| Conversations | Chat was a single request/answer call without persisted history. | Per-user project conversations, saved messages/citations, follow-up context. |
| Handover summaries | No summary workflow. | Manual/AI draft, PM edit, explicit publication. |
| Notifications | No in-app request-outcome workflow. | Persist notifications for the appropriate recipients. |
| Frontend | README mentioned React/Electron, but no frontend implementation was in the archive. | Connected React/TypeScript pages and a restricted Electron shell. |
| Dependency setup | Large UTF-16 pip-freeze file mixed many unrelated packages. | Separate core and optional AI requirements; normal UTF-8 files and JavaScript lockfiles. |
| Local operation | Setup required manual steps and ad hoc schema scripts. | Native no-Docker setup/start/stop, bootstrap, visible health, and detailed guides. |

## Why a fresh database is required

The new schema separates company identity from username, adds approval and meeting states, stores extracted sections and messages, and changes API identifiers. Reusing the old schema without a tested migration would risk incorrect ownership or lost relationships.

For that reason the recommended database is `handover_ai_v2`. Preserve the original database and uploads. If old real project data must be imported later, write a deliberate migration that maps each company, user, project, document, and version, then verify the resulting permissions and source counts. The setup scripts do not silently rename, delete, or reinterpret old data.

## What the rebuild does not prove by itself

Passing API/build checks does not establish a 100% correct model, a fixed response time on every machine, Windows packaging compatibility, or production deployment readiness. The included test report and evaluation guide separate deterministic application checks from model-quality and target-machine validation. That distinction gives the project an honest, explainable evaluation record.
