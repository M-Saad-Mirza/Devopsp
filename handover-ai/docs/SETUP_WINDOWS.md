# Windows setup and operation

## 1. Install the prerequisites

Install the 64-bit editions and reopen your terminal after installation:

| Tool | Purpose | Official download |
| --- | --- | --- |
| Python 3.12 recommended; 3.11 also accepted by setup | FastAPI and the local processing pipeline | https://www.python.org/downloads/windows/ |
| Node.js 22.12+ or 24 LTS | Build React and run Electron | https://nodejs.org/en/download |
| PostgreSQL | Store users, projects, files, requests, and history | https://www.postgresql.org/download/windows/ |
| Ollama (optional for chat) | Fallback, summaries and meeting item extraction | https://ollama.com/download/windows |
| VS Code | Read and edit the project | https://code.visualstudio.com/download |

Select the Python launcher during Python installation. Keep the PostgreSQL password you create; the project setup will ask for it. Open Ollama if using its generation features. Docker is not used.

Check the tools in PowerShell:

```powershell
py -3.12 --version
node --version
npm.cmd --version
ollama --version
```

If you installed Python 3.11, use `py -3.11 --version` instead. The setup script chooses an installed supported Python automatically. Models and AI libraries need several gigabytes of disk space; the precise installation size depends on the selected models, platform wheels, package cache, and your uploaded data. Leave additional room for version history and backups.

## 2. Extract the project and open VS Code

Extract the whole ZIP first; do not run it from inside the archive viewer. Choose a writable path such as `C:\Projects\handover-ai`. Paths with spaces are supported by the scripts. Open VS Code, choose **File → Open Folder**, and select the folder containing `setup.ps1`.

Choose **Terminal → New Terminal**, with PowerShell as the terminal shell. The VS Code Python extension should use `backend\.venv\Scripts\python.exe` after setup. The `.vscode` folder contains a backend debug configuration and build tasks.

## 3. Full local AI setup with PostgreSQL

Run from the project folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup.ps1 -Demo -InstallAI -DownloadModels -Desktop
```

The execution-policy setting applies only to the current PowerShell process. It allows these downloaded project scripts to run without changing the machine-wide policy.

Setup performs the following work:

1. Creates `backend/.venv` and installs the core Python dependencies.
2. If there is no `.env`, asks for the PostgreSQL server, port, database account, new database name, and password.
3. Tests the database connection. If the database does not exist, offers to create it with the supplied account using UTF-8 encoding and `template0`. If that account cannot create databases, create a UTF-8 database in pgAdmin and rerun setup.
4. Writes a private `.env` with a new random JWT signing key. Existing `.env` files are kept as they are.
5. Installs optional AI dependencies, installs the frontend dependencies from its lockfile, and builds the frontend.
6. Creates the application schema and, with `-Demo`, the demonstration accounts and sample project.
7. With `-DownloadModels`, prepares the trained Qwen base, embedding and Whisper caches. Add `-Ollama` to pull the configured Ollama model.
8. With `-Desktop`, installs the Electron shell dependencies.

Use a **fresh database name**, for example `handover_ai_v2`. The old backend used different entities and identifiers. This package does not run destructive migration commands against the original schema.

If using pgAdmin, connect to your PostgreSQL server, right-click **Databases → Create → Database**, enter `handover_ai_v2`, and choose the database account as owner. Then run setup and enter the same account and database name. For local evaluation the default `postgres` account works; for a longer-lived installation use a dedicated account that owns this database.

The full command downloads real models. It can take time on the first run. If a package or download fails, read the reported error, correct the connection/prerequisite, and rerun the same command. Setup does not reset stored data or passwords that already exist.

### Own administrator instead of demo users

Omit `-Demo`:

```powershell
.\setup.ps1 -InstallAI -DownloadModels -Desktop
```

The bootstrap CLI asks for the initial company and administrator details. Sign in with that account and create PM and employee accounts in **Users**. Create a project and assign its members in **Projects**.

Use `-InitOnly` when adding dependencies later and you only need schema initialization, without creating or prompting for an administrator.

## 4. Start and stop

```powershell
.\start.ps1 -Desktop
```

The backend serves the built frontend at `http://127.0.0.1:8000`; Electron opens that address. To use your normal browser instead:

```powershell
.\start.ps1
```

To start the backend without opening a window:

```powershell
.\start.ps1 -NoBrowser
```

To stop the backend and Electron processes launched by this project:

```powershell
.\stop.ps1
```

The launcher records process ID, start time, executable, and project directory under `.runtime`. Stop checks that identity before stopping a process. It does not kill every Python/Node process and does not stop your PostgreSQL or Ollama services. Logs are `.runtime/backend.log` and `.runtime/backend-error.log`.

The normal server uses one Uvicorn worker because the local vector store and meeting-processing coordination are designed for one process. Do not add multiple workers without redesigning that coordination.

### Port already occupied

Use a different local port:

```powershell
.\start.ps1 -Port 8001 -Desktop
```

The launcher passes that port to Electron. A previously launched instance of this project's backend is reused with its recorded port. The development Vite proxy still targets port 8000 unless you adjust its configuration.

## 5. Explicit SQLite quick start

If PostgreSQL is not installed yet, the core application can run in a local SQLite mode:

```powershell
.\setup.ps1 -SQLite -Demo
.\start.ps1
```

This is useful for checking the UI, authentication, uploads, approvals, project permissions, manual summaries, and activity. AI features require their actual dependencies and models; they do not substitute fake answers.

`-SQLite` only affects creation of the first `.env`. It does not replace the `DATABASE_URL` in an existing `.env`. To move to PostgreSQL, stop the application, retain the old `.env` and data as a backup, create a new PostgreSQL configuration, and bootstrap a fresh database. Importing old SQLite records is a separate migration task.

## 6. Add or prepare AI after core setup

Prepare the trained chatbot and other local models (Ollama is optional for chat):

```powershell
.\setup.ps1 -InstallAI -DownloadModels -InitOnly
```

For the default model configuration, equivalent manual commands from the project root are:

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-ai.txt
ollama pull qwen2.5:3b
cd backend
.\.venv\Scripts\python.exe -m app.services.prepare_models --trained --embeddings --whisper
```

Use the **Settings** service status to check the configured chatbot model, embedding cache, and Whisper cache. Restart the backend after changing model configuration. Reindex documents when changing embedding models; embeddings from different models are not interchangeable.

For a Linux development machine using CPU-only PyTorch, you can first install `torch==2.9.1` from `https://download.pytorch.org/whl/cpu` into the backend virtual environment, then install `requirements-ai.txt`. This avoids pulling a CUDA stack you do not intend to use. The Windows instructions above use the normal Windows wheels.

The initial configuration uses `BAAI/bge-small-en-v1.5` for embeddings and Whisper `base` for transcription. The project's evaluated content scope is English. Changing the model does not automatically validate new languages or accuracy. Models prepared by the helper are stored under `DATA_DIR/models`. Ordinary uploads do not trigger unannounced model downloads.

For a reproducible full Python dependency resolution on **Windows with Python 3.12**, the package also includes `backend/requirements-windows-py312.lock.txt`. It is optional and platform/interpreter-specific; do not use it as a Python 3.11 or Linux lockfile. After creating the Python 3.12 virtual environment, you can install that file with the environment's `python.exe -m pip install -r ...` command. The ordinary setup keeps core and AI installations separate so a core-only run does not download the full model stack.

### Audio limits

Supported meeting files are WAV, MP3, M4A, OGG, WEBM, and FLAC. The upload limit is **100 MB**, and transcription accepts recordings up to **two hours**. Use a short recording for the evaluation. If the file does not expose a readable finite duration, export it as WAV or MP3 and upload the exported file. The service checks duration before decoding the whole recording; it does not treat an indefinite live stream as a normal meeting file.

## 7. Work in VS Code

After setup, open two terminals. Stop `start.ps1`'s server first so the port is free.

Backend terminal:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Frontend terminal:

```powershell
cd frontend
npm run dev
```

Open the Vite URL. The frontend calls `/api` and Vite proxies it to `127.0.0.1:8000`. Hash routes allow the same screens to work in the desktop window. After editing, build the UI again:

```powershell
cd frontend
npm run build
```

Run the backend's tests using the backend virtual environment after installing its test requirements. Test data is separate from your normal database; do not set your live database as a test database. See [TEST_REPORT.md](TEST_REPORT.md) for the precise validation commands and results.

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

## 8. Build an Electron executable

Run on Windows:

```powershell
cd desktop
npm ci
npm run check
npm run package:win
```

The portable `.exe` is written to `desktop/release/`. It is a desktop client for the already running local server. It does not bundle PostgreSQL, Python, uploads, a database, Ollama, or model weights. Use `start.ps1 -NoBrowser` before opening it. The executable is unsigned unless you separately configure code signing; this package does not claim a signed Windows release.

## Backup and recovery

The relational database holds user/project permissions, requests, versions, extracted content, and history. `backend/data` holds uploaded bytes, the vector index, and prepared model caches. These pieces must be backed up consistently.

For a small local installation, stop the app before a backup. With PostgreSQL, use pgAdmin's **Backup** action or `pg_dump` in custom format for `handover_ai_v2`, and copy `backend/data` and the private `.env` to your backup location. With SQLite, copy the whole data directory after stopping the app, including the database file. Do not back up a SQLite file by copying it while writes are in progress.

Restore the database and corresponding data directory together, keep the same configuration or update paths intentionally, and start the app. If the vector store was not restored, rebuild indexing from the retained current documents after preparing the models. Old document history and approved transcripts remain in the relational database. Changing a signing key invalidates current login tokens, so users must sign in again.

The demo is not a hosted public service. The provided launcher binds only to `127.0.0.1`. A network deployment needs a separate decision about HTTPS, server access, backups, and monitoring; these scripts do not expose a port to the internet.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `py`, `node`, or `npm` not found | Reopen the terminal after installation and check PATH. |
| Python version rejected | Use 64-bit Python 3.11 or 3.12 for this dependency set. |
| PostgreSQL connection refused | Start the PostgreSQL Windows service; confirm host and port. |
| Password authentication failed | Check the database account/password in `.env`; do not paste the secret in screenshots. |
| Database does not exist | Create the fresh database in pgAdmin, or allow setup to create it with a permitted account. |
| Port 8000 is in use | Stop this project's instance with `stop.ps1`, or use `start.ps1 -Port 8001`. |
| Frontend not built | Run `npm ci` then `npm run build` in `frontend/`. |
| Electron cannot connect | Start the backend first; confirm `/api/health` in the browser. |
| AI unavailable | Install AI dependencies and prepare local models. For Ollama features, open Ollama and pull the configured model. |
| Document indexing failed | Read its status; fix the model/dependency issue, then PM uses Reindex. The upload is retained. |
| Empty PDF rejected | The PDF may be scanned image pages. Provide a text-searchable PDF; OCR is not included. |
| Meeting processing failed | Check audio type, the 100 MB/two-hour limits, and local models, then retry. If duration is unknown, export as WAV/MP3. PM can correct the transcript before approval. |
| Stale request | A newer version exists. Cancel/resubmit the employee request against the current version. |
| Handover generation too large | One generation is limited to 100,000 source-text characters and 500 sections. Write a manual brief or split the material into smaller projects; the app will not silently omit the rest. |
| Screen shows no projects | Admin/PM must assign the user to a project. |
| A 503 response from AI | Core app is running, but a real AI dependency/model is unavailable; no invented answer is returned. |
