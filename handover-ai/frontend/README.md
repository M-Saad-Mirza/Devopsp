# Handover AI frontend

React and TypeScript interface for the Handover AI FastAPI backend. It uses Vite for development/building, React Router hash routes, and ordinary CSS. There is no frontend API key or cloud service requirement.

## Development

Use Node.js 22.12 or newer. Start the backend on `http://127.0.0.1:8000` using the root setup guide, then run:

```bash
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Both the development server and the local preview proxy `/api` requests to the backend. `npm run build` checks TypeScript and writes the production interface into `dist/`. FastAPI serves that folder directly, and the Electron window opens the FastAPI address. See the root README for the full project launch steps.

## Pages

| Page | Purpose |
| --- | --- |
| Sign in | Username/password authentication; no automatic demo login |
| Overview | Live project/document/request/meeting counts and recent activity |
| Projects | Create/edit projects and manage assigned team members |
| Documents | Upload, extracted-text previews, version history, PM replacement, employee change requests |
| Approvals / My requests | Preview proposed files; review, cancel, and track requests |
| Meetings | Upload recordings, start transcription, edit PM review drafts, approve, retry indexing |
| Ask Handover | Private conversation history, local AI answers, and clickable source citations |
| Handovers | AI-generated or manual drafts, PM editing and publication, employee reading |
| Activity | Scoped audit events and project filters |
| Notifications | Real request and project notifications with persistent read status |
| Team management | Administrator account creation, role changes, activation and password reset |
| Settings | Profile, password change and local-service health |

The selected project in the top bar controls project-specific pages. Approvals, activity and notifications can span all projects the account is permitted to access. Archived projects remain readable, while mutation controls are unavailable.

## Code map

- `src/api.ts`: authenticated requests and safe error display.
- `src/context.tsx`: authentication and selected-project state.
- `src/types.ts`: API response types.
- `src/hooks.ts`: asynchronous resource loading and display helpers.
- `src/components/`: shared controls, navigation, previews and citations.
- `src/pages/`: the actual page workflows.
- `src/styles.css`: responsive layout, component styling and accessibility states.

Access tokens are stored in browser session storage and removed on logout or an expired session. The backend enforces permissions independently of which buttons are displayed. Document previews show extracted text; uploaded files are not executed or exposed through public file URLs. AI failures stay visible and never turn into invented demonstration answers.

## Optional browser acceptance check

The browser harness runs real frontend/backend interactions in a temporary SQLite database. It creates explicit demo accounts, checks the role and approval flows, and removes the temporary database when it finishes. It does **not** use your real backend database or `.env` data directory.

From the repository root, after installing the backend and building the frontend:

```bash
python -m pip install playwright
python -m playwright install chromium
python frontend/tests/browser_smoke.py
```

If the `python` command is not the environment where Playwright was installed, use the appropriate Python executable. The script finds the backend virtual environment itself. Use `--browser /path/to/chromium` for an already installed compatible browser, `--port 8765` to choose the temporary API port, and `--screenshots /path/to/output` for screenshots and a JSON result report.

The browser check deliberately makes AI services unavailable so it can verify clear error handling. It tests audio upload and the manual transcript review path; it does not claim to test model-generated answers or transcription accuracy. The backend has separate integration tests for those boundaries.

## Formatting and validation

```bash
npm run format:check
npm run build
```

Run `npm run format` when changing source files. The project lockfile records the resolved dependency versions.
