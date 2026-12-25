"""Shared utilities: SSE fan-out manager and memory-safe file tailer."""
import asyncio
import json
import os
import time
from collections import deque
from typing import Awaitable, Callable, List, Optional, Tuple

# --- SSE Manager (multi-client fan-out) ---

class SSEManager:
    """One unbounded queue per connected client; broadcasts never block."""

    def __init__(self):
        self.queues: List[asyncio.Queue] = []

    @property
    def subscriber_count(self) -> int:
        return len(self.queues)

    def broadcast(self, message: dict) -> None:
        payload = f"data: {json.dumps(message)}\n\n"
        for q in self.queues:
            q.put_nowait(payload)

    async def subscribe(self, initial: Optional[str] = None, heartbeat_seconds: float = 15):
        q: asyncio.Queue = asyncio.Queue()
        self.queues.append(q)
        try:
            if initial is not None:
                yield initial
            while True:
                try:
                    frame = await asyncio.wait_for(q.get(), timeout=heartbeat_seconds)
                    yield frame
                except asyncio.TimeoutError:
                    # Keep proxies/clients alive; ignored by EventSource
                    yield ": ping\n\n"
        finally:
            self.queues.remove(q)


# --- Ring buffer (bounded in-memory catch-up store) ---

class RingBuffer:
    def __init__(self, maxlen: int = 200):
        self.buf = deque(maxlen=maxlen)

    def add(self, item) -> None:
        self.buf.append(item)

    def last(self, n: int) -> list:
        items = list(self.buf)
        return items[-n:] if n > 0 else []


# --- Memory-safe backward reader (O(n) memory, never loads the whole file) ---

def last_n_lines(path: str, n: int, chunk_size: int = 64 * 1024) -> List[str]:
    """Return the last *n* lines of a file using backward chunked seeks.

    Reads at most ~n lines plus a few chunks, regardless of total file size.
    A final line without a trailing newline is included as a (partial) line.
    """
    if n <= 0 or not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        file_size = f.tell()
        if file_size == 0:
            return []

        data = b""
        block = chunk_size
        while True:
            read_size = min(block, file_size)
            file_size -= read_size
            f.seek(file_size)
            data = f.read(read_size) + data
            # n newlines are enough to delimit the last n complete lines
            if data.count(b"\n") >= n or file_size == 0:
                break
            block *= 2

    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    return [line.decode("utf-8", "replace").rstrip("\r") for line in lines[-n:]]


# --- Append-only tailer (background watcher) ---

class TailWatcher:
    """Watches an append-only file and streams new lines to an async hook.

    - Holds a single file handle; seeks to end on start.
    - Polls for new bytes in chunks (never reads the existing file body).
    - Detects rotation/truncation via fstat and re-opens at offset 0.
    - Carries partial lines across polls (no torn lines emitted).
    - All file I/O runs in a worker thread so the event loop stays free.
    """

    def __init__(
        self,
        path: str,
        on_line: Callable[[str, int], Awaitable[None]],
        poll_interval: float = 0.2,
        chunk_size: int = 256 * 1024,
    ):
        self.path = path
        self.on_line = on_line
        self.poll_interval = poll_interval
        self.chunk_size = chunk_size
        self.offset = 0
        self.seq = 0
        self.rotations = 0
        self._fh = None
        self._buf = b""
        self._rotate_flag = False
        self._task: Optional[asyncio.Task] = None

    # -- blocking I/O (runs in a thread) --

    def _poll_once(self) -> Tuple[bool, List[str]]:
        """Read newly appended bytes. Returns (file_present, new_lines)."""
        if self._fh is None:
            try:
                self._fh = open(self.path, "rb")
                self.offset = self._fh.seek(0, os.SEEK_END)
                return True, []
            except OSError:
                return False, []

        st = os.fstat(self._fh.fileno())
        if st.st_size < self.offset:
            # Rotated or truncated: start over from the beginning.
            self.rotations += 1
            self.offset = 0
            self._rotate_flag = True
            self._buf = b""
            self._fh.seek(0)

        lines: List[str] = []
        while True:
            data = self._fh.read(self.chunk_size)
            if not data:
                break
            self.offset += len(data)
            self._buf += data
            while b"\n" in self._buf:
                line, self._buf = self._buf.split(b"\n", 1)
                lines.append(line.decode("utf-8", "replace").rstrip("\r"))
        return True, lines

    # -- async driver --

    async def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
            self._task = None
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    async def _run(self) -> None:
        while True:
            try:
                present, lines = await asyncio.to_thread(self._poll_once)
            except OSError:
                # File handle became invalid (deleted on Windows): re-open.
                self._fh = None
                await asyncio.sleep(self.poll_interval)
                continue

            if present and lines:
                if getattr(self, "_rotate_flag", False):
                    self._rotate_flag = False
                    await self.on_line("__rotated__", self.seq)
                for line in lines:
                    self.seq += 1
                    await self.on_line(line, self.seq)
            elif getattr(self, "_rotate_flag", False):
                # Truncated but nothing appended yet - notify now so clients see it.
                self._rotate_flag = False
                await self.on_line("__rotated__", self.seq)
            await asyncio.sleep(0 if (present and lines) else self.poll_interval)
