# Requirements, scope, and traceability

## Requirement sources and precedence

This rebuild uses the supplied **Handover AI FYP Presentation Requirements**, **Project Proposal Handover AI 1**, the uploaded backend, and the user's later permission/setup corrections. The presentation is the later technical baseline: its slides 10–12 specify React/TypeScript/Electron, FastAPI/LlamaIndex, PostgreSQL/Chroma, local Ollama Qwen2.5 3B, BGE embeddings, and faster-whisper.

The proposal described LangChain, WhatsApp, and containerization. The later presentation replaces the RAG framework with LlamaIndex and makes extra integrations optional; the user explicitly requested no Docker and a simpler necessary scope. This package uses in-app notifications. It does not claim to implement the original WhatsApp requirement.

The later permission correction requires employee updates/deletions to receive PM approval, while employee additions and PM additions/replacements are direct. That correction takes precedence over older diagrams and the old backend's direct employee modification endpoints.

## Functional requirements

IDs below follow presentation slides 5–6. “Implemented path” identifies where a reviewer can exercise the behavior; it is not a substitute for the recorded test result.

| ID | Requirement | Implemented path / demonstration |
| --- | --- | --- |
| FR-01 | Authorized users create and manage projects. | Projects create/edit/archive and membership management by Admin or assigned PM. |
| FR-02 | Organize documents by project. | Project selection, scoped Documents page, project-scoped API. |
| FR-03 | Extract PDF, Word, and Excel text. | PyMuPDF, python-docx, openpyxl extraction and text preview; TXT also supported. |
| FR-04 | Separate company repositories. | Company foreign keys, same-company project/user authorization, source keys scoped to company/project. |
| FR-05 | Search relevant meeting information. | Approved meeting transcripts/items are eligible RAG sources. |
| FR-06 | Answer from authorized documents and meetings. | Current-source allow-list, filtered retrieval, local answer generation. |
| FR-07 | Display file/page or meeting references. | Source title, locator, excerpt, document version, transcript time markers where available. |
| FR-08 | Admin manages users, roles, and permissions. | Users page and project membership management; server checks active role and membership. |
| FR-09 | View previous questions and answers. | Per-user persistent chat list and message history within current project access. |
| FR-10 | Authorized document updates/removal. | Direct PM replacements; employee owner requests; PM review; version history; soft deletion. |
| FR-11 | Transcribe recordings. | Local faster-whisper processing, saved transcript, visible failure/retry state. |
| FR-12 | Extract decisions, action items, assigned tasks. | Local extraction to structured items; PM correction/approval, owner and due-date fields. |
| FR-13 | Follow-up questions retain relevant context. | Prior messages included with the new authorized retrieval request. |
| FR-14 | Prevent unauthorized restricted access. | Backend tenant/project/ownership checks for lists, details, previews, mutations, chat, and summaries. |

## Additional agreed workflow requirements

| Requirement | Behavior |
| --- | --- |
| Employee additions need no PM permission. | A valid new document is stored immediately within an assigned active project. |
| Employee replacements/deletions require PM permission. | Pending request with reason and base version; no active change before approval. |
| PM can upload/change documents. | Direct add/replace endpoints restricted to PM in an assigned active project. |
| Review outcomes must be visible. | Request state, reviewer/note, in-app notification, activity record. |
| Handover content must be reviewable. | Manual or AI-assisted summary draft; PM edits and publishes. |
| Keep implementation explainable. | Three fixed roles, a modular local API, clear version/request states, and an evaluation walkthrough. |
| No Docker. | Native setup/start/stop scripts; PostgreSQL and Ollama installed on the machine. |

## Scope decisions made explicit

- An employee can request replacement/deletion of **their own uploads**. The messages did not explicitly settle whether employees should change everyone else's documents; owner-only is the narrower implemented permission and is shown in the UI.
- A PM can replace documents in an assigned project directly. There is **no direct PM delete endpoint**; the implemented deletion path is an employee request reviewed by the PM.
- Admin manages accounts/access and can inspect authorized company content. This role does not mutate documents or approve employee document requests.
- PM and employee can upload meeting recordings. PM reviews/corrects and approves meeting knowledge.
- Meeting audio is bounded to 100 MB and two hours. A recording with unknown duration must be exported as a finite WAV/MP3 file before processing.
- Users see their own chat histories; shared chat-history browsing is not included.
- AI handover generation considers all current allowed source sections and accepts at most 100,000 text characters and 500 sections. It rejects larger source sets with a clear error rather than truncating them silently. Manual summary writing remains available.
- Document previews show extracted text, page/section/sheet locators, and source excerpts. They are not a full Word/Excel editor or pixel-perfect Office renderer.
- Scanned image-only PDFs require text/OCR preparation outside this app. OCR, video analysis, speaker identification, and collaborative document editing are outside scope.
- The evaluated content scope is **English**, matching presentation slide 9. Choosing a multilingual Whisper model alone does not establish multilingual application support.
- In-app workflow messages are included. WhatsApp, email, Slack, HR/payroll, and external enterprise integrations are outside this rebuild.
- The desktop executable is a local client. A turnkey offline installer containing database engines and model weights is not supplied.

## Non-functional requirements and what must be measured

Presentation slides 7–8 define the following targets. Do not describe a target as achieved merely because code exists.

| ID | Target | Evidence / remaining evaluation |
| --- | --- | --- |
| NFR-01 | Standard query answer within 10 seconds in a defined environment. | Measure cold/warm latency on target hardware and report document set/model configuration. |
| NFR-02 | Authentication before protected operations. | API checks and authentication tests. |
| NFR-03 | Permission enforcement during retrieval/generation. | Backend authorization tests and retrieval allow-list tests. |
| NFR-04 | Company data isolation. | Cross-company project/document/chat tests; inspect the recorded test report. |
| NFR-05 | Invalid files/errors do not crash the application. | Invalid upload tests; visible indexing/processing failure paths. |
| NFR-06 | Simple desktop interface. | UI walkthrough and user task-completion evaluation on Windows. |
| NFR-07 | Evaluate retrieval and answer accuracy. | Create a fixed question/answer benchmark; human score model answers against sources. |
| NFR-08 | Verifiable source references. | Citation metadata tests plus human check that the cited passage supports each answer. |
| NFR-09 | Defined data handling. | Default local processing/storage and combined database/file backups documented. |
| NFR-10 | Modular implementation. | Separate routers, model layer, extraction, AI services, frontend pages, and desktop wrapper. |
| NFR-11 | Supported OS/hardware compatibility. | Python/Node constraints documented; Windows install and Electron packaging require local validation. |
| NFR-12 | Operate within target resource limits. | Record RAM, disk, CPU and model load behavior on the demonstration computer. |
| NFR-13 | Add users/projects/documents without redesign. | Scoped relational records and indexed retrieval; load capacity still requires measurement. |
| NFR-14 | Recover without corrupting stored data. | Atomic workflow changes, visible retry state, and backup procedure; practice a restore. |

## Suggested evaluation record

For every benchmark question record: role/user, company/project, allowed sources, expected answer and locator, actual answer, actual citations, correctness judgement, elapsed time, and cold/warm model state. Include unsupported questions and questions about another project/company. A denial test passes when restricted information never enters the returned answer or citation.

Use a short reproducible meeting recording with known decisions/tasks to evaluate transcription and extraction separately. PM review is part of the workflow and should not be hidden when reporting model accuracy.

The code verification report in this package records the checks run during construction. It does not claim model-quality or Windows/hardware results that were not executed.
