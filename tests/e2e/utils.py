"""Small shared helpers for the E2E suite (sync Playwright)."""


class Selectors:
    """Stable, centralized selectors - single source of truth for the suite."""

    # App-specific regions
    STATUS_TEXT = "#status-text"
    EVENT_LOG = "[data-testid=event-log]"
    HEALTH_INFO = "[data-testid=health-info]"
    LINES_INPUT = "[data-testid=lines-input]"
    APPEND_BTN = "[data-testid=append-btn]"
    DEMO_BTN = "[data-testid=demo-btn]"
    CLEAR_BTN = "[data-testid=clear-btn]"
    REFRESH_BTN = "[data-testid=refresh-btn]"

    @classmethod
    def by_test_id(cls, test_id: str) -> str:
        """data-testid selector (most stable)."""
        return f"[data-testid={test_id}]"
