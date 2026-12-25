# Real-Time Log Viewer — Documentation

**Deployed URL**: https://real-time-log-viewer-production.up.railway.app
**Hosting**: Railway (single-service Docker, root `Dockerfile`)
**Generated**: 2026-12-25
**Repository**: https://github.com/RamyaGarg/real-time-log-viewer

---

## 🎯 Overview

Built for 75-minute machine coding interviews. Demonstrates:

- **FastAPI** backend with async background tasks
- **Server-Sent Events (SSE)** for real-time UI updates
- **Exponential backoff retry** for resilient operations
- **Vanilla JS + Tailwind CDN** frontend (zero build step)
- **Single-service deployment** (backend serves static assets)

---

## 🔌 API Endpoints

- `GET /` — Tailwind UI (serves `static/index.html`)
- `GET /health` — health check (status, log path, ring size, SSE subscriber count, active rotations, watcher state)
- `GET /api/tail?lines=10` — last N lines (backward chunked seek; O(N) memory, multi-GB safe)
- `GET /events?lines=10` — SSE stream; first event is `start` (seed of last N lines), then live `line` / `status` events
- `POST /log/append` — append `count` × `message` lines (validated 1–500 lines, message ≤ 2000 chars)
- `POST /log/demo` — kick off ~20s of sample traffic in the background
- `GET /` static — the backend serves `static/` at the site root

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **tail -f streaming** | Append-only log tailer; rotation/truncation detected and announced |
| **Last-10 seed** | Initial UI load reads only the last N lines (no full-file reads) |
| **SSE live updates** | No page reloads — lines stream as the file grows |
| **Multi-client** | Each browser tab gets its own SSE cursor; many clients in parallel |
| **Health endpoint** | `/health` for load-balancer checks + live subscriber count |
| **O(N) memory** | Backward chunked seek, so a multi-GB log costs only the requested window |

---

## 🏗 Architecture

```
┌─────────────┐   POST /log/append   ┌──────────────────────────────┐
│  Browser UI │ ───────────────────▶ │  FastAPI  (single service)   │
│  (many)     │   SSE GET /events    │                              │
│             │ ◀─────────────────── │  TailWatcher → SSEManager    │
└─────────────┘   seed + live lines  │                              │
                                      │  RingBuffer(200) (in-memory) │
                                      └─────────────┬──────────────┘
                                                    ▼  incremental poll
                                            logs/app.log
                                         (append-only file)
```

---

## 🚀 Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Start server
python backend/main.py

# Open http://localhost:8000
```

---

## 🧪 Testing

```bash
# Manual verification (see scripts/test_commands.txt)
curl http://localhost:8000/health

# E2E Tests (Playwright via pytest)
pip install playwright pytest-playwright
playwright install chromium
PLAYWRIGHT_BASE_URL=http://localhost:8001 python -m pytest tests/e2e -v
```

---

## 📦 Deployment

### Live Instance (Railway)
| | |
|---|---|
| **Public URL** | https://real-time-log-viewer-production.up.railway.app |
| **Host** | Railway (single-service Docker — root `Dockerfile`) |
| **Health** | `GET /health` → `{"status":"healthy", …, "watch_active":true}` |
| **Region** | `ams` (Railway Europe) |

The container binds Railway's injected `PORT` (default 8000 locally). A log
file is created at `logs/app.log` on first boot.

### Re-deploy from source
```bash
# 1. Authenticate
railway login

# 2. Create a project and link it (run inside the repo root)
railway init --name real-time-log-viewer

# 3. Upload + build + run the root Dockerfile
railway up -d

# 4. Expose a public domain
railway domain            # → https://<name>-production.up.railway.app
```

### Render (alternative)
1. Connect GitHub repo to Render
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `python backend/main.py`
4. Auto-deploys on push to `main`

### Environment Variables
| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `8000` | Port to bind (auto-set by platform) |
| `LOG_DIR` | `./logs` | Directory of the watched log file |
| `LOG_FILE` | `app.log` | Log file name (path = `$LOG_DIR/$LOG_FILE`) |

---

## 📁 Project Structure

```
{repo}/
├── backend/
│   ├── main.py          # FastAPI app (lifespan, auto-port detection, SSE/REST routes)
│   ├── utils.py         # SSEManager, RingBuffer, last_n_lines, TailWatcher
│   └── models.py        # Pydantic models (AppendRequest with bounds)
├── static/
│   └── index.html       # Tailwind + vanilla JS UI with SSE
├── tests/
│   └── e2e/             # Playwright E2E tests (pytest)
├── scripts/
│   ├── test_commands.txt    # Manual curl tests
│   ├── code_review.py       # Code cleanup
│   ├── setup_project.py     # Project initialization
│   ├── sse_smoke.py         # SSE stream smoke test
│   ├── rot_smoke.py         # Rotation-detection smoke test
│   ├── deploy.py            # GitHub PR + deploy + docs helper
│   └── deploy.sh            # Shell deploy helper
├── CLAUDE.md            # 6-phase workflow
├── requirements.txt     # Python deps
├── Procfile             # Start command (python backend/main.py)
├── Dockerfile           # Container build (python:3.11-slim)
├── render.yaml          # Render Blueprint
└── README.md            # Quick start
```

---

## 🔧 Extending the Starter

### Add SQLite Persistence
```python
# backend/main.py
import sqlite3
conn = sqlite3.connect("jobs.db", check_same_thread=False)
```

### Add Authentication
```python
# middleware
@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    token = request.headers.get("Authorization")
    # validate...
```

### Add More Endpoints
Follow the pattern in `main.py`:
```python
@app.get("/api/new-endpoint")
async def new_endpoint():
    return {"data": "value"}
```

---

## 📝 License

MIT - Use freely for interviews and learning.