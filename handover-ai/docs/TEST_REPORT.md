# Construction and verification report

Date: 3 December 2026.

This report records executed checks for the supplied source package. It distinguishes application workflow tests, real local-model checks, and checks that still depend on the target Windows computer.

## Results

| Check | Result | What it establishes |
| --- | --- | --- |
| Backend suite on SQLite | **49 passed** | Authentication, company/project boundaries, role enforcement, upload/extraction, document requests, versions, deletion, meetings, chat/summaries, notifications, retrieval guards, and the real Ollama HTTP connector against a controlled test server. |
| Core HTTP suite on PostgreSQL 16.2 / UTF-8 | **26 passed** | The same core workflows work with PostgreSQL, including concurrent approvals. These are a subset of the 49 checks, not 26 additional unique tests. |
| Browser acceptance | **16 checks passed; zero JavaScript runtime errors** | Real React UI communicating with a real FastAPI server and an isolated SQLite database. No mocked production API data. |
| Frontend production build | **Passed** | TypeScript type checking and Vite production bundling. |
| Python dependency consistency | **Passed** | `python -m pip check` reported no broken requirements in the verification environment. |
| Real embedding/retrieval | **Passed** | Downloaded `BAAI/bge-small-en-v1.5` loaded locally and retrieved the expected source passage with its page locator through the production adapter and Chroma. |
| Real speech transcription | **Passed** | Downloaded Whisper `base` processed a real FLAC speech sample on CPU and produced nonempty timestamped text. |
| Windows/Python 3.12 dependency resolution | **Passed** | `uv pip compile` resolved the combined core/AI dependency set for `x86_64-pc-windows-msvc`; the resolved file is included. This is not a Windows installation execution. |
| Electron entrypoint syntax | **Passed** | `node --check desktop/main.cjs`. |
| Repeat bootstrap/configuration | **Passed** | Repeated demo/bootstrap commands preserved existing account hashes, files and record counts; existing `.env` bytes were preserved. |

## Backend checks in detail

The tests exercise employee uploads without approval; employee refusal at direct replacement/admin endpoints; ownership checks; pending-update isolation from current knowledge; PM approval/rejection; cancellation; duplicate pending requests; stale base revisions; document deletion; and prior-version history.

They also exercise cross-company and unassigned-project access, revoked memberships, deactivated accounts, password/session invalidation, private chat history and follow-ups, AI failures without half-saved conversations, meeting approval before retrieval, published-only employee summaries, notification ownership, archived projects, and requester removal before approval.

The concurrent approval check submits two reviews for one request. It verifies one success, one conflict response, and exactly one new version. Longer inference checks verify that permissions, session versions, and current sources are rechecked after the model operation.

Extraction checks use actual PDF, DOCX, XLSX and TXT files. They verify PDF page locators, ordered Word paragraphs/tables, spreadsheet column positions, UTF-16 input, bounded text sections, invalid or renamed files, empty files and image-only PDF errors.

Retrieval checks deliberately supply stale, foreign-company, unknown, tampered and invalid-index vector records. Only authorized current canonical SQL text is accepted. A separate integration test uses real Chroma persistence and LlamaIndex chunking with deterministic test embeddings to verify storage/filter behavior independently from model quality.

Tests use explicit test doubles for selected AI operations so permission/state checks do not depend on a model's wording. Those doubles live in `backend/tests/`; the application runtime has no simulated answer or simulated transcription fallback.

## Browser acceptance checks

1. Employee signs in and sees the scoped dashboard.
2. Employee uploads a document directly.
3. An employee update request stays pending while version 1 stays current.
4. An assigned PM previews and approves the proposed update.
5. Version 2 becomes current and version 1 remains viewable.
6. PM creates and publishes a manual handover, which the employee can then read.
7. PM uploads an audio file, edits a review draft, adds an action item and approves the meeting.
8. Missing AI dependencies produce an actionable error and retain the drafted question.
9. Project, activity, notifications and settings pages render correctly.
10. Marking notifications read persists.
11. Mobile navigation works with no horizontal page overflow.
12. An employee deletion request leaves the active document available until approval.
13. Employee access to user administration is blocked.
14. PM approval removes the deleted document from the active list.
15. Admin can create an account and sees document viewer controls without editor controls.
16. A request-decision notification opens the exact reviewed request, including after it leaves the Pending list.

Login, dashboard, documents, review dialog and mobile screenshots were inspected during construction. The screenshots contain disposable demonstration data. The browser harness does not claim to have tested model generation or automatic speech transcription; its AI-unavailable case is deliberate.

## Real model and connector checks

The production embedding adapter loaded the downloaded BGE model from `DATA_DIR/models` using local-only loading. It indexed and retrieved a known project passage and returned the expected page locator.

The production speech adapter loaded Whisper `base` locally and transcribed the public speech fixture from [faster-whisper's test data](https://github.com/SYSTRAN/faster-whisper/blob/master/tests/data/jfk.flac). The check verified timestamp formatting and expected speech content. The fixture is not bundled into this project or used as demonstration meeting content.

This live speech check revealed an incompatibility between faster-whisper 1.2.1 and PyAV 19. The delivered requirements pin **PyAV 16.0.1**, and the real transcription check passed with that version.

The real LlamaIndex/Ollama HTTP client was exercised against a local controlled HTTP server. The test verified the configured model, message history, non-streaming requests, JSON mode for meeting extraction, and response handling. **Live Qwen2.5 3B generation was not executed in this construction environment.** Answer quality, meeting-item extraction quality, long-recording behavior and inference speed must be evaluated with the actual model on the demonstration machine.

## Platform limits

The verification host ran Linux, Python 3.12.16 and Node 24.22.3. PostgreSQL 16.2 was started in an isolated test process. A headless Chromium build exercised the browser UI.

PowerShell startup/shutdown on Windows, graphical Electron execution, and creation/execution of the portable Windows `.exe` were **not run here**. Their source and configuration were reviewed and the JavaScript entrypoint syntax was checked. The ZIP contains the source, setup scripts and packaging configuration; it is not a preinstalled Windows application or a bundled database/model installer.

The proposal's latency, accuracy, resource-use and capacity targets are evaluation targets. This report does not claim those targets have been met by the real language model.

## Reproduce the checks

From `backend/`, with the project environment activated:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest tests -q
python -m pip check
```

The normal test suite creates a temporary SQLite database. To run the core suite against PostgreSQL, create a **dedicated disposable test database**, then set `TEST_DATABASE_URL` to its SQLAlchemy connection URL and run `python -m pytest tests/test_core.py -q`. The fixture drops/recreates the test tables. Never point it at project data; the database name is required to contain `test` or `qa`.

From `frontend/`:

```powershell
npm ci
npm run build
```

See `frontend/tests/browser_smoke.py` and `frontend/README.md` for the optional browser harness. It uses disposable data and needs Playwright plus a Chromium executable.

After installing and starting the actual models, from `backend/`:

```powershell
python -m app.services.check_models
python -m app.services.check_models --full
python -m app.services.check_models --audio "C:\Recordings\sample-meeting.wav"
```

The `--full` check runs a real tiny source-grounded question through embeddings, retrieval and the configured Ollama model, then removes its diagnostic vectors. It does not change project documents. The `--audio` check verifies actual speech processing on the supplied recording.
