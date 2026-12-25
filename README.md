# Real-Time Log Viewer (tail -f Clone)

Watch a large append-only log file and stream new lines to a web page in real time — no page reloads.

**Repository**: https://github.com/RamyaGarg/real-time-log-viewer

## How It Works

- The backend tails the log file incrementally (seek/append-only reads — the multi-GB file is never loaded into memory).
- New lines are broadcast to all connected clients via **SSE** (`/events`), with REST (`/api/tail`) for the initial last-N-lines load.
- The UI loads only the last 10 lines on first paint, then subscribes to the SSE stream for live updates.
- Multiple simultaneous browser clients each get their own independent cursor; slow clients catch up without blocking others.

## 🚀 Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Start the server (Local)
python backend/main.py
```
Server runs at `http://localhost:8000`.

## 🛠 Features Included

- **Single-Service Architecture**: FastAPI backend serves static frontend assets (no CORS).
- **Real-time Sync**: Built-in Server-Sent Events (SSE) manager for live logs/state.
- **Tailwind Ready**: Frontend uses Tailwind CDN for zero-build-time UI.
- **Cloud Ready**: Auto-binds to `PORT` environment variable.
- **E2E Testing**: Playwright tests for critical user flows.
- **Code Review**: Automated cleanup script removes dead code, risky comments.
- **Deploy Pipeline**: Push → PR → Merge → Deploy → Generate docs.

## 📂 Structure

```
real-time-log-viewer/
├── backend/
│   ├── main.py          # FastAPI app (lifespan, auto-port detection, SSE/REST routes)
│   ├── utils.py         # SSEManager, RingBuffer, last_n_lines, TailWatcher
│   └── models.py        # Pydantic models (AppendRequest with bounds)
├── static/
│   └── index.html       # Tailwind UI with SSE integration
├── tests/
│   └── e2e/             # Playwright E2E tests
├── scripts/
│   ├── test_commands.txt    # Manual curl verification
│   ├── code_review.py       # Code cleanup & security scan
│   ├── setup_project.py     # Project initialization
│   ├── sse_smoke.py         # SSE stream smoke test
│   ├── rot_smoke.py         # Rotation-detection smoke test
│   └── deploy.py            # GitHub PR + deploy + docs
├── CLAUDE.md            # 6-phase workflow with STOP gates
├── requirements.txt     # Python deps
├── Procfile             # Render/Railway start command
├── Dockerfile           # Container build (python:3.11-slim)
├── render.yaml          # Render Blueprint
└── README.md            # This file
```

## 🎯 6-Phase Workflow (75 Minutes)

| Phase | Time | Command | Output |
|-------|------|---------|--------|
| 0. Architecture | 5-8 min | `/architect "problem"` | Flow diagram, API contract, data schema |
| 1. Backend | 20-25 min | `/backend` | Working FastAPI + SSE |
| 2. Frontend | 15-20 min | `/frontend` | Live Tailwind UI |
| 3. E2E Tests | 5-8 min | `/e2e-tests` | Playwright test suite |
| 4. Code Review | 5 min | `/code-review` | Cleaned, secure code |
| 5. Deploy | 5-10 min | `/deploy` | Live URL + `DOCS.md` |

Run full workflow: `/full-run "problem statement"`

## 🧪 Testing

```bash
# Manual verification
curl http://localhost:8000/health

# E2E Tests (Playwright via pytest — start the app on :8001 first: PORT=8001 python backend/main.py)
pip install playwright pytest-playwright
playwright install chromium
python -m pytest tests/e2e -v
```

## 🔍 Code Review

```bash
# Clean code, remove dead code, scan for security issues
python scripts/code_review.py
```

## 🚀 Deploy

```bash
# Requires: gh auth login
python scripts/deploy.py
```

This will:
1. Commit & push to GitHub
2. Create PR (if on feature branch) and merge
3. Trigger auto-deploy on Render/Railway
4. Generate `DOCS.md` with features and live URL

## 📡 API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Tailwind UI (`static/index.html`) |
| GET | `/health` | Health check + SSE subscriber count |
| GET | `/api/tail?lines=10` | Last N lines of the log (backward seek, O(N) memory) |
| GET | `/events?lines=10` | SSE stream — `start` seed, then live `line` / `status` events |
| POST | `/log/append` | Append `count` × `message` lines (validated bounds) |
| POST | `/log/demo` | Background sample-traffic generator (~20s) |

## 🏗 Architecture Diagram

```
┌─────────────┐  POST /log/append   ┌────────────────────────────┐
│  Browser UI │ ──────────────────▶ │  FastAPI (single service)  │
│  (many)     │   SSE GET /events   │                            │
│             │ ◀────────────────── │  TailWatcher → SSEManager  │
└─────────────┘  seed + live lines  │  RingBuffer(200) in-memory │
                                     └──────────────┬─────────────┘
                                                    ▼  incremental poll
                                             logs/app.log
```

## 📦 Deployment

### Render (recommended)
1. New Web Service → GitHub repo @ `main` → deploy via **Blueprint** (reads repo-root `render.yaml`) or **Dockerfile**
2. Render builds the repo-root `Dockerfile` (`python:3.11-slim`) — `PORT` auto-set, health check on `/health`

> No browser runtime needed — the app is a single FastAPI service; Playwright is a dev/test dependency only.

### Railway
1. Connect the GitHub repo at [railway.app](https://railway.app) — the root `Dockerfile` is detected and built automatically
2. (Plain-Python alternative: use the `Procfile` start command `web: python backend/main.py`)

Both auto-deploy on push to `main`.

## 🎨 Customization

- **Add SQLite**: Import `sqlite3` in `main.py`, replace `db` dict
- **Add Auth**: Add middleware in `main.py` checking `Authorization` header
- **Add Endpoints**: Follow `@app.get/post` pattern in `main.py`
- **Extend UI**: Edit `static/index.html` with Tailwind classes

## 📝 License

MIT - Use freely for interviews and learning.