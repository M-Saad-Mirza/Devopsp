# Run the full application with the trained HandoverAI chatbot

The default chatbot loads the existing 1,000 GPU-update LoRA adapter in
`fine_tuning/trained/adapter/` on top of Qwen2.5-0.5B-Instruct. This is the
original React/FastAPI application, with its existing SQL permissions, project
documents, approved meetings, Chroma retrieval, chat history and citations.
No training or API key is needed to run it. The ~1 GB base model is downloaded
once during setup; inference thereafter is local. Keep the full repository
layout so the adapter can be found. The standalone launcher is still available.

## GitHub Codespaces

1. Open the repository, click **Code → Codespaces**, open or create a codespace.
2. In its terminal, run `git pull --ff-only origin main` from the repo root
   (save any local edits first). Use Python 3.11 or 3.12 and Node 22.12+/24.
3. For a new demo database, run:

   ```bash
   bash handover-ai/setup.sh --demo
   bash handover-ai/start.sh
   ```

   Setup uses SQLite only when creating a new .env. It preserves an existing
   PostgreSQL/SQLite configuration and database. To create a real administrator
   instead, omit `--demo`. To keep existing accounts, use `--init-only`.
   First setup downloads dependencies, base, embeddings and speech models.
4. In Codespaces **Ports**, forward port 8000 (Private), then **Open in Browser**.
   Keep the terminal running. Sign in using your existing account, or use the
   demo credentials printed by setup. Stop with Ctrl+C; resume with start.sh.
   Don't make a demo port public.

## Windows PowerShell

Install 64-bit Python 3.12, Node.js 22.12+ or 24 LTS and Git. For the project's
PostgreSQL mode, install/start PostgreSQL too. In a terminal:

```powershell
git clone https://github.com/M-Saad-Mirza/Devopsp.git
cd Devopsp
cd handover-ai
Set-ExecutionPolicy -Scope Process Bypass
.\setup.ps1 -SQLite -Demo -InstallAI -DownloadModels
.\start.ps1
```

If you already cloned the repo, use `git pull --ff-only origin main` rather than
cloning again. Omit `-SQLite` for a new PostgreSQL configuration; setup asks for
connection details. Use `-InitOnly` instead of `-Demo` for an existing database.
For a first real administrator, omit both flags. Existing .env and data stay intact.
Open http://127.0.0.1:8000 if the browser doesn't open automatically.
Stop with `.\stop.ps1`. For an Electron window add `-Desktop` to setup and start.
The root Run_HandoverAI.bat still runs the separate passage-Q&A demo, not the full app.

## Check the installed model

Open /api/health in the app browser. Look for `ai.chat_provider: trained`,
`ai.model: ready`, `ai.embeddings: ready` and the HandoverAI LoRA model name.
This is a file/dependency availability check; run actual inference:

```bash
cd handover-ai/backend
.venv/bin/python -m app.services.check_models --full
```

Windows (inside handover-ai):

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.services.check_models --full
```

In the demo, select Client Portal and ask "Who owns the upload and approval test
cases?" or "What is the demonstration release target?" Open the citation to check
the source. First question may be slower while models load. For your actual project,
upload documents or approve meetings before asking targeted questions.

## Ollama settings (optional for chat)

In `handover-ai/backend/.env`, these are the defaults (missing keys use defaults):

```dotenv
CHAT_PROVIDER=trained
OLLAMA_FALLBACK=false
```

Set `OLLAMA_FALLBACK=true` to allow Ollama generation if the trained model fails
or returns no supported answer. Set `CHAT_PROVIDER=ollama` for Ollama-only chat.
Install/start Ollama and run `ollama pull qwen2.5:3b` (or your configured model).
On Windows, setup accepts `-Ollama` to pull the model. Restart the backend after
changing settings. Ollama is still needed for the original generative handover
summaries and meeting task extraction; Whisper transcription remains separate.
Use a trusted local Ollama endpoint; a remote endpoint would receive project text.

## Context and model limitations

The adapter was trained on 512-token examples. The chatbot uses the original QA
template, with a 512-token total budget including 96 reserved response tokens.
Retrieved excerpts are split into overlapping token windows and tried in
retrieval order; an overlong question or excessive number of windows returns
an actionable error. The first supported answer span wins, and the exact source
is attached. The conservative span check rejects paraphrases and unsupported
text; it does not guarantee the answer is relevant or correct. The small model
is best for focused fact questions, not multi-document synthesis. History still
helps retrieval; use self-contained questions (or opt into Ollama for follow-ups).
A no-answer response is possible even when evidence exists. No model is trained
on private project documents during use.

If an interrupted install created a .venv without pip, setup preserves the
incomplete directory and recreates it, installing the matching Linux venv
package when passwordless sudo is available. Otherwise install the suggested
package and rerun setup. Do not delete backend/.env or backend/data.
The initial download and installation time varies by connection and machine.
