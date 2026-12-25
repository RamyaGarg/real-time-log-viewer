"""Real-Time Log Viewer: tail a large append-only log file and stream it over SSE."""
import asyncio
import json
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse

# Robust import for both direct run and module run
try:
    from backend.utils import SSEManager, RingBuffer, last_n_lines, TailWatcher
    from backend.models import (
        HealthResponse, TailResponse,
        AppendRequest, AppendResponse, DemoRequest, DemoResponse,
    )
except ImportError:
    from utils import SSEManager, RingBuffer, last_n_lines, TailWatcher
    from models import (
        HealthResponse, TailResponse,
        AppendRequest, AppendResponse, DemoRequest, DemoResponse,
    )

# --- Configuration ---
LOG_DIR = Path(os.environ.get("LOG_DIR", "logs"))
LOG_PATH = Path(os.environ.get("LOG_PATH", LOG_DIR / "app.log"))
RING_MAXLEN = 200

# --- Global state ---
sse_manager = SSEManager()
ring = RingBuffer(maxlen=RING_MAXLEN)
_log_lock = asyncio.Lock()  # guards append-only writes to the log file
watcher: Optional[TailWatcher] = None


# --- Startup / Shutdown (lifespan) ---
@asynccontextmanager
async def lifespan(_: FastAPI):
    global watcher
    _seed_log_file()
    # Backfill the ring from the existing file tail so SSE 'start' seeds
    # reflect the current log. Memory-safe: backward chunked seek, O(N).
    for line in await asyncio.to_thread(last_n_lines, str(LOG_PATH), RING_MAXLEN):
        ring.add(line)
    watcher = TailWatcher(str(LOG_PATH), on_line=_on_line)
    await watcher.start()
    print(f"Watching log file: {LOG_PATH}")
    yield
    await watcher.stop()


app = FastAPI(title="Real-Time Log Viewer", lifespan=lifespan)


def _seed_log_file() -> None:
    """Ensure the log file exists with a few seed lines."""
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not LOG_PATH.exists() or LOG_PATH.stat().st_size == 0:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            ts = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
            f.write(f"[{ts}] INFO Log file initialized by tail service\n")
            f.write(f"[{ts}] INFO Ready to stream appended lines\n")


async def _on_line(line: str, seq: int) -> None:
    """Hook: ring buffer + SSE fan-out for every new log line."""
    if line == "__rotated__":
        sse_manager.broadcast({
            "type": "status",
            "detail": "log file rotated or truncated - restarted from beginning",
            "seq": seq,
        })
        return
    ring.add(line)
    sse_manager.broadcast({"type": "line", "seq": seq, "text": line})


# --- Middleware: request logging + global error handling ---
@app.middleware("http")
async def log_requests(request, call_next):
    t0 = time.time()
    try:
        response = await call_next(request)
        print(f"INFO: {request.method} {request.url.path} - {response.status_code} "
              f"({(time.time() - t0) * 1000:.2f}ms)")
        return response
    except Exception as e:
        print(f"ERROR: Unhandled exception on {request.url.path}: {e}")
        return JSONResponse(status_code=500, content={"error": "Internal Server Error", "detail": str(e)})


# --- Routes ---

@app.get("/health", response_model=HealthResponse)
async def health():
    size = LOG_PATH.stat().st_size if LOG_PATH.exists() else 0
    return HealthResponse(
        status="healthy",
        log_file=str(LOG_PATH),
        file_size_bytes=size,
        tail_offset=watcher.offset,
        subscribers=sse_manager.subscriber_count,
        rotations=watcher.rotations,
        watch_active=watcher._task is not None and not watcher._task.done(),
    )


@app.get("/api/tail", response_model=TailResponse)
async def tail(lines: int = Query(default=10, ge=1, le=500)):
    """Last N lines via backward chunked seek - O(N) memory on multi-GB files.

    curl "http://localhost:8000/api/tail?lines=10"
    """
    data_lines = await asyncio.to_thread(last_n_lines, str(LOG_PATH), lines)
    size = LOG_PATH.stat().st_size if LOG_PATH.exists() else 0
    return TailResponse(lines=data_lines, line_count=len(data_lines), offset=size, file_size=size)


@app.get("/events")
async def events(buffer_lines: int = Query(default=10, ge=0, le=500, alias="lines")):
    """SSE stream: 'start' seed event, then 'line' and 'status' events.

    curl -N "http://localhost:8000/events"
    """
    seed = {"type": "start", "lines": ring.last(buffer_lines)}
    initial = f"data: {json.dumps(seed)}\n\n"
    return StreamingResponse(sse_manager.subscribe(initial=initial), media_type="text/event-stream")


@app.post("/log/append", response_model=AppendResponse)
async def append_log(request: AppendRequest):
    """Append lines to the watched log file (simulate a producer).

    curl -X POST http://localhost:8000/log/append \\
      -H "Content-Type: application/json" \\
      -d '{"count": 5, "message": "order processed"}'
    """
    ts = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    if request.lines:
        entries = [f"[{ts}] INFO {line}" for line in request.lines]
    else:
        msg = request.message or "appended line"
        entries = [f"[{ts}] INFO {msg} #{i}" for i in range(request.count)]
    block = "\n".join(entries) + "\n"
    async with _log_lock:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(block)
    return AppendResponse(appended=len(entries), total_bytes=LOG_PATH.stat().st_size)


@app.post("/log/demo", response_model=DemoResponse)
async def demo_fill(request: DemoRequest):
    """Bulk-fill the log with generated lines (E2E can simulate a large file cheaply).

    curl -X POST http://localhost:8000/log/demo \\
      -H "Content-Type: application/json" \\
      -d '{"count": 1000, "bytes_per_line": 128}'
    """
    ts = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    pad = "x" * max(0, request.bytes_per_line - 60)
    lines = [f"[{ts}] INFO demo-line-{i:06d} {pad}" for i in range(request.count)]
    block = "\n".join(lines) + "\n"
    async with _log_lock:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(block)
    return DemoResponse(total_lines=request.count, file_size=LOG_PATH.stat().st_size)


# --- Static UI ---
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def get_index():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    import uvicorn
    import socket
    preferred_port = int(os.environ.get("PORT", 8000))
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("0.0.0.0", preferred_port))
        port = preferred_port
    except OSError:
        print(f"Port {preferred_port} is in use, finding available port...")
        port = preferred_port + 1
    print(f"Starting Real-Time Log Viewer on port {port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
