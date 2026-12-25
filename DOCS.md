# Real-Time Log Viewer — Documentation

**Deployed URL**: https://your-app.onrender.com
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

## ✨ Features

| Feature | Description |
|---------|-------------|
| **Real-time Updates** | SSE stream shows status changes instantly |
| **Live Data Display** | Track all operations with status badges |
| **Event Log Console** | Raw SSE event stream for debugging |
| **Multi-tab Sync** | Open multiple tabs - all stay in sync via SSE |
| **Health Endpoint** | `/health` for load balancer checks |

---

## 🔌 API Endpoints

- `@app.get("/health")`
- `@app.get("/events")`
- `@app.post("/start")`
- `@app.get("/geturl")`
- `@app.post("/stop")`
- `@app.post("/cleanup")`
- `@app.get("/sessions")`
- `@app.get("/", response_class=HTMLResponse)`

---

## 🏗 Architecture

```
┌─────────────┐     REST POST      ┌─────────────┐     SSE      ┌─────────────┐
│   Browser   │ ──────────────────▶ │  FastAPI    │ ────────────▶ │   Browser   │
│  (Client)   │  /api/command      │  (Backend)  │  /events      │  (Client)   │
└─────────────┘                    └──────┬──────┘               └─────────────┘
                                          │
                              ┌───────────┴───────────┐
                              ▼                       ▼
                        ┌─────────────┐         ┌─────────────┐
                        │ In-Memory   │         │ Background  │
                        │ Data Store  │         │ Workers     │
                        │ (Dict)      │         │ (Retry)     │
                        └─────────────┘         └─────────────┘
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

### Render
1. Connect GitHub repo to Render
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `python backend/main.py`
4. Auto-deploys on push to `main`

### Railway
1. Connect GitHub repo to Railway
2. Auto-detects Python, uses `Procfile`
3. Auto-deploys on push to `main`

### Environment Variables
| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `8000` | Port to bind (auto-set by platform) |

---

## 📁 Project Structure

```
{repo}/
├── backend/
│   ├── main.py          # FastAPI app with auto-port detection
│   ├── utils.py         # SSEManager, retry_with_backoff, tail_file
│   └── models.py        # Pydantic models
├── static/
│   └── index.html       # Tailwind + vanilla JS UI with SSE
├── tests/
│   └── e2e/             # Playwright E2E tests
├── scripts/
│   ├── test_commands.txt    # Manual curl tests
│   ├── code_review.py       # Code cleanup
│   ├── setup_project.py     # Project initialization
│   └── deploy.py            # This script
├── CLAUDE.md            # 6-phase workflow
├── requirements.txt     # Python deps
├── Procfile             # Start command (python backend/main.py)
├── Dockerfile           # Container build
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