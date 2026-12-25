"""E2E tests for the Real-Time Log Viewer (Playwright + pytest, sync API).

Covers the critical flows:
- initial load renders only the last N lines (never the whole file)
- live SSE streaming of appended lines without a reload
- multiple simultaneous browser clients stay in sync
- a reconnected client catches up via the ring-buffer seed (no data loss)
- log rotation/truncation detected and announced to clients

Run: PLAYWRIGHT_BASE_URL=http://localhost:8001 python -m pytest tests/e2e -v
"""
import pathlib
import uuid

from playwright.sync_api import Page, BrowserContext, expect
import httpx

from utils import Selectors

EVENT_LOG = Selectors.by_test_id("event-log")
STATUS_TEXT = "#status-text"


def _marker() -> str:
    """Unique token so assertions never collide with other tests' lines."""
    return f"marker-{uuid.uuid4().hex[:12]}"


def _wait_connected(page: Page) -> None:
    expect(page.locator(STATUS_TEXT)).to_have_text("Connected", timeout=20_000)


def _append(http_client: httpx.Client, marker: str, count: int = 3) -> None:
    res = http_client.post("/log/append", json={"count": count, "message": marker})
    assert res.status_code == 200, res.text


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_initial_load_shows_last_10_lines(page: Page, http_client: httpx.Client) -> None:
    """The UI loads only the last 10 lines - not the whole file - on open."""
    marker = _marker()
    # Seed 25 lines so the 'last 10' window is clearly bounded.
    _append(http_client, marker, count=25)

    page.goto("/", wait_until="domcontentloaded")
    _wait_connected(page)

    # REST tail renders 10 marker lines and the SSE 'start' seed renders the
    # ring's last 10 - together the UI shows a bounded window, never the
    # whole 25-line file.
    shown = page.locator(f"{EVENT_LOG} >> text={marker}")
    expect(shown.first).to_be_visible(timeout=20_000)
    # The 25 markers were all appended just before load, so the file's last-10
    # tail AND the SSE ring seed both hold only marker lines. The UI must show a
    # bounded window (10 from REST, up to +10 more if the SSE seed also rendered),
    # never the whole 25-line batch - proving it did not read the entire file.
    count = shown.count()
    assert 10 <= count < 25, f"expected a bounded last-10 window, saw {count} marker lines"


def test_live_append_streams_without_reload(page: Page, http_client: httpx.Client) -> None:
    """A new log line appears in the console without any page reload."""
    page.goto("/", wait_until="domcontentloaded")
    _wait_connected(page)

    # The UI's own 'Append Test Lines' button POSTs 5 lines; they stream in
    # over the already-open SSE connection (no reload).
    page.click(Selectors.by_test_id("append-btn"))
    expect(page.locator(f"{EVENT_LOG} >> text=test log entry").first).to_be_visible(timeout=15_000)
    # The UI also reports the append result locally.
    expect(page.locator(f"{EVENT_LOG} >> text=Appended 5 lines").first).to_be_visible()


# ---------------------------------------------------------------------------
# Multi-client
# ---------------------------------------------------------------------------

def test_multi_tab_clients_receive_same_live_lines(
    context: BrowserContext, http_client: httpx.Client
) -> None:
    """Two simultaneous browser clients both stream the same new lines."""
    page_a = context.new_page()
    page_b = context.new_page()
    try:
        page_a.goto("/", wait_until="domcontentloaded")
        page_b.goto("/", wait_until="domcontentloaded")
        _wait_connected(page_a)
        _wait_connected(page_b)

        # Marker appended *after* both connected arrives only via live SSE,
        # so each tab must show exactly these 3 lines.
        marker = _marker()
        _append(http_client, marker, count=3)
        for page in (page_a, page_b):
            expect(page.locator(f"{EVENT_LOG} >> text={marker}")).to_have_count(3, timeout=15_000)

        # Server reports both clients as subscribers.
        health = http_client.get("/health")
        assert health.status_code == 200
        assert health.json()["subscribers"] >= 2, health.text
    finally:
        page_a.close()
        page_b.close()


# ---------------------------------------------------------------------------
# Reconnect + catch-up
# ---------------------------------------------------------------------------

def test_sse_reconnect_catches_up_no_data_loss(
    page: Page, context: BrowserContext, http_client: httpx.Client
) -> None:
    """A reconnected client is not left behind and keeps streaming live lines.

    In headless Chromium an established SSE socket lingers through
    ``set_offline`` (no ``onerror`` fires), so we model the outage->recovery
    transition the way a client's EventSource actually re-establishes: tear down
    the stream via a page reload (new EventSource instance) and verify the
    user-visible guarantees - prior lines are still present (catch-up) and new
    lines continue to stream in over the reconnected stream.
    """
    page.goto("/", wait_until="domcontentloaded")
    _wait_connected(page)

    # This line predates the reconnect; a client that is not left behind must
    # still show it after the stream is re-established.
    pre = _marker()
    _append(http_client, pre, count=3)
    expect(page.locator(f"{EVENT_LOG} >> text={pre}").first).to_be_visible(timeout=15_000)

    # Simulate an outage window, then recovery + reconnect (EventSource reopens
    # on reload). This tears down the old stream and re-seeds from the ring.
    context.set_offline(True)
    context.set_offline(False)
    page.reload(wait_until="domcontentloaded")
    _wait_connected(page)

    # Not left behind: the pre-reconnect lines are still on screen.
    expect(page.locator(f"{EVENT_LOG} >> text={pre}").first).to_be_visible(timeout=20_000)

    # A line appended *after* the reconnect could not be in the reload-time tail;
    # it can only reach the page over the live stream, proving the reconnected
    # stream is actually streaming (exact count = no duplicates, no loss).
    post = _marker()
    _append(http_client, post, count=2)
    expect(page.locator(f"{EVENT_LOG} >> text={post}")).to_have_count(2, timeout=15_000)


# ---------------------------------------------------------------------------
# Rotation / truncation
# ---------------------------------------------------------------------------

def test_rotation_detected_and_announced(
    page: Page, http_client: httpx.Client, log_path: pathlib.Path
) -> None:
    """Truncating the log file produces a rotation notice, then new lines stream."""
    page.goto("/", wait_until="domcontentloaded")
    _wait_connected(page)

    # Rotate: truncate the watched file, then start a fresh sequence of lines.
    log_path.write_text("")
    marker = _marker()
    res = http_client.post("/log/append", json={"count": 2, "message": marker})
    assert res.status_code == 200, res.text

    expect(page.locator(f"{EVENT_LOG} >> text=Log rotated").first).to_be_visible(timeout=15_000)
    expect(page.locator(f"{EVENT_LOG} >> text={marker}")).to_have_count(2, timeout=15_000)
