"""Base Handler — abstract interface for all platform application handlers."""

from abc import ABC, abstractmethod
from typing import Dict, Any


class BaseHandler(ABC):
    """Abstract base class for platform-specific job application handlers.

    All platform handlers (LinkedIn, Greenhouse, Lever, etc.) must subclass this
    and implement the `apply` method.
    """

    PLATFORM: str = "unknown"

    def __init__(self):
        pass

    @abstractmethod
    def apply(self, job: Dict[str, Any], page, profile: Dict[str, Any]) -> Dict[str, Any]:
        """Apply to a single job.

        Args:
            job: dict with keys like title, company, url, source
            page: Playwright Page object (browser already open)
            profile: dict of user profile data

        Returns:
            dict with:
                status: "SUCCESS" | "FAILED" | "SKIPPED" | "REQUIRES_MANUAL_ACTION"
                error: str (optional error message)
                screenshots: list of screenshot paths
                job: the original job dict
        """
        ...

    def _save_screenshot(self, page, job_title: str, step: str) -> str:
        """Save a debug screenshot. Returns the path."""
        from urllib.parse import quote
        from pathlib import Path
        from app.utils.logger import log

        try:
            Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
            tsafe = quote(job_title.replace(" ", "_"))[:30] if job_title else "unknown"
            path = f"screenshots/applications/{self.PLATFORM}_{tsafe}_{step}.png"
            page.screenshot(path=path, full_page=True)
            log.info(f"[SCREENSHOT] {path}")
            return path
        except Exception:
            return ""

    def _capture_confirmation(self, page) -> Dict[str, str]:
        """Capture proof of application: final URL and page title."""
        try:
            return {
                "confirmation_url": page.url,
                "confirmation_title": page.title(),
            }
        except Exception:
            return {"confirmation_url": "", "confirmation_title": ""}

    def _record(self, job: Dict[str, Any], status: str, error: str = "",
                screenshots: list = None, confirmation_url: str = ""):
        """Record application outcome via the tracker service."""
        from app.services.application_tracker import record_application
        record_application(job, status, error, screenshots=screenshots or [],
                           confirmation_url=confirmation_url)
