# Handover AI

A local project handover application with a React interface, a FastAPI backend, and an optional Electron desktop window. The system stores project documents and reviewed meeting knowledge, then answers questions from the current knowledge that the signed-in user is allowed to access.

**This package runs without Docker.** It is a rebuild of the supplied backend with a new schema. Use a fresh database such as `handover_ai_v2`; keep the original project and database as a backup.

## Run with the trained chatbot

See [trained HandoverAI setup for Codespaces and Windows](docs/TRAINED_MODEL.md). The trained LoRA chatbot is the default; Ollama is optional for chat and still used for generative summaries and meeting extraction.

## Start on Windows

Install **64-bit Python 3.12** (3.11 is also supported by the setup), **Node.js 22.12+ or 24 LTS**, **PostgreSQL** (or SQLite quick start). Install and open Ollama only if you want its generation features. VS Code is recommended for reading and changing the source.

Extract the ZIP to a normal writable folder, open that `handover-ai` folder in VS Code, and open a PowerShell terminal. Run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup.ps1 -Demo -InstallAI -DownloadModels -Desktop
.\start.ps1 -Desktop
```

Setup asks for your PostgreSQL connection and can create a new database using that account if you choose. It creates a random signing key, installs the application, builds the frontend, creates demonstration accounts, and downloads the configured local models. It does not overwrite an existing `backend/.env` or reset a database.

The app is also available in a browser at **http://127.0.0.1:8000**. To stop the processes launched for this project:

```powershell
.\stop.ps1
```

For a smaller first run that exercises login, document approvals, projects, and manual summaries before installing AI, use the explicit SQLite quick-start mode:

```powershell
.\setup.ps1 -SQLite -Demo
.\start.ps1
```

SQLite is an optional local evaluation mode. **PostgreSQL is the project stack and the default setup.** Changing database engines later does not transfer existing data automatically. AI operations show a clear unavailable message until their packages and models are prepared.

Detailed prerequisites, PostgreSQL setup, model preparation, VS Code development, and troubleshooting are in [the Windows setup guide](docs/SETUP_WINDOWS.md).

## Demo accounts

These accounts are created only when setup/bootstrap is explicitly run with `-Demo` / `--demo`:

| Role | Username | Password |
| --- | --- | --- |
| Administrator | `demo.admin` | `HandoverDemo!2026` |
| Project manager | `demo.pm` | `HandoverDemo!2026` |
| Employee | `demo.employee` | `HandoverDemo!2026` |

Use these accounts with fictional evaluation data. For real project data, run setup without `-Demo`, create your own administrator, and provision named users through the Users page. Password changes sign out existing sessions. See [the demonstration walkthrough](docs/DEMO_GUIDE.md) for a complete role-by-role evaluation.

## What the application does

| Area | Behavior |
| --- | --- |
| Authentication | Password hashing, bearer sessions, active-user checks, and password changes. |
| Company and project access | Company isolation; employees and PMs see assigned projects. |
| Projects | Create and edit project workspaces; assign members; archive projects as read-only. |
| Documents | Upload PDF, DOCX, XLSX, or TXT; preview extracted text; keep version history and indexing state. |
| Document approvals | Employee replacement/deletion requests remain pending until an assigned PM reviews them. |
| Meetings | Upload audio; transcribe locally; extract decisions/tasks; PM corrects and approves the result. |
| Project chat | Persistent conversations, follow-up context, source excerpts, document/page or meeting references. |
| Handover summaries | PM creates a manual or AI-assisted draft, reviews it, and publishes it for employees. |
| Notifications and activity | In-app workflow notifications and scoped audit/activity records. |
| Administration | Create users, manage roles and active status, and manage project access. |
| Desktop | Electron displays the same local application served by FastAPI. |

AI handover generation reads the current allowed source sections. A single generation accepts at most **100,000 text characters and 500 sections**; a larger project receives an explicit size-limit error instead of a silently incomplete summary. A PM can still write a manual brief or organize the material into smaller projects.

### Document permissions

| Action | Employee | Project manager | Administrator |
| --- | --- | --- | --- |
| View assigned/authorized project documents | Yes | Yes | Company-wide |
| Add a new document | Directly | Directly | No |
| Replace a document | Request on own upload; PM approval required | Directly in assigned project | No |
| Delete a document | Request on own upload; PM approval required | Approve/reject employee request | No |
| Review employee change requests | No | Assigned projects | No |
| Manage users and roles | No | No | Yes |

The server enforces these rules. Hiding a button is not the permission check. A pending replacement never changes the visible current version or enters the search index as approved knowledge. If a PM replaces a file while an employee request is pending, the old request becomes stale and cannot overwrite the newer version.

## Technology

| Layer | Implementation |
| --- | --- |
| Interface | React, TypeScript, Vite |
| Desktop window | Electron |
| API and data model | FastAPI, Pydantic, SQLAlchemy |
| Main database | PostgreSQL; explicit SQLite mode for local evaluation/tests |
| Local RAG | LlamaIndex, ChromaDB, BAAI/bge-small-en-v1.5 embeddings |
| Local language model | Trained Qwen2.5-0.5B LoRA for chat; Ollama optional for chat and required for summaries/extraction |
| Transcription | faster-whisper with the configured local model |
| File extraction | PyMuPDF, python-docx, openpyxl |

`backend/requirements.txt` contains core dependencies. `backend/requirements-ai.txt` adds the local AI pipeline. JavaScript lockfiles are included. The ZIP does not bundle PostgreSQL, Node, Python, Electron binaries, or multi-gigabyte model weights; setup installs/downloads them on your machine.

## Folder map

```text
handover-ai/
  backend/                 FastAPI application, schema, bootstrap, tests
    app/routers/           Authentication and feature endpoints
    app/services/          Document extraction and local AI adapters
    data/                  Created at runtime: uploads, vectors, models, SQLite if selected
  frontend/                React pages and shared components
  desktop/                 Electron shell and Windows portable build command
  scripts/                 Configuration and shared Windows script helpers
  samples/                 Fictional files for approval and RAG demonstrations
  docs/                    Setup, requirements, architecture, demo, and verification notes
  setup.ps1                Install/configure/build
  start.ps1                Start local API/UI, optionally Electron
  stop.ps1                 Stop only processes recorded for this project
```

## Development and checks

Use `start.ps1` for the built application. To develop the UI with hot reload, open two VS Code terminals after setup:

```powershell
# Terminal 1
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
# Terminal 2
cd frontend
npm run dev
```

Open the Vite address printed in terminal 2. Its `/api` requests are proxied to the backend. Stop the built backend first if port 8000 is occupied. Swagger API documentation is at **http://127.0.0.1:8000/docs** while the backend is running.

Build the frontend with `npm run build` from `frontend/`. Run backend tests with the backend virtual environment and the test dependencies listed in the backend documentation. The supplied [test report](docs/TEST_REPORT.md) records the checks actually run; model accuracy and latency must also be measured on your target Windows machine.

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

For a Windows portable Electron **shell**, start the backend and run:

```powershell
cd desktop
npm ci
npm run package:win
```

The generated executable is in `desktop/release/`. It opens the local backend; it is not a bundled PostgreSQL/Python/model installation. The normal project launcher remains `start.ps1 -Desktop`.

## Data and evaluation boundaries

Documents, extracted text, transcripts, chat messages, and handover summaries stay on the configured machine by default. Model downloads require internet during preparation. Chat inference is in-process by default. Optional Ollama calls use the configured loopback service. Initial setup creates no external messaging integration.

Back up the PostgreSQL database **and** `backend/data`, and keep the private `.env` in your secure backup. The original database is not automatically migrated into this fresh schema. Detailed recovery guidance is in [the setup guide](docs/SETUP_WINDOWS.md#backup-and-recovery).

The presentation's 10-second answer target is an evaluation target, not a promise about every laptop. Audio duration, model cache, processor, memory, document size, and concurrent work affect runtime. See [requirements and scope](docs/REQUIREMENTS.md) and [architecture](docs/ARCHITECTURE.md) before your evaluation.
