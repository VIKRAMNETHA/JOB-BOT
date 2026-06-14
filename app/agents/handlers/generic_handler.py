"""Generic Handler — Phase 4 fallback for unknown career sites.

Attempts to detect form fields and fill them using the form engine.
Best-effort application for sites not covered by specific handlers.
"""

from typing import Dict, Any
from app.utils.logger import log
from app.agents.handlers.base import BaseHandler
from app.agents.form_engine import fill_form, upload_resume, find_submit_button
from app.agents.account_manager import ensure_authenticated


class GenericHandler(BaseHandler):
    PLATFORM = "generic"

    def apply(self, job: Dict[str, Any], page, profile: Dict[str, Any]) -> Dict[str, Any]:
        url = job.get("url", "")
        title = job.get("title", "Unknown")
        log.info(f"[GENERIC] Starting application for: {title}")

        screenshots: list = []
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)
            screenshots.append(self._save_screenshot(page, title, "01_loaded"))

            # Handle auth if needed
            ensure_authenticated(page, self.PLATFORM, profile)
            screenshots.append(self._save_screenshot(page, title, "02_after_auth"))

            # Detect and fill all form fields
            filled = fill_form(page, profile, skip_unknown=False)
            log.info(f"[GENERIC] Filled fields: {filled}")
            screenshots.append(self._save_screenshot(page, title, "03_form_filled"))

            # Upload resume
            resume = profile.get("resume_path", "")
            if resume:
                upload_resume(page, resume)
                screenshots.append(self._save_screenshot(page, title, "04_resume_uploaded"))

            # Find and click submit
            submit_selector = find_submit_button(page)
            if submit_selector:
                page.locator(submit_selector).first.click()
                page.wait_for_timeout(3000)
                screenshots.append(self._save_screenshot(page, title, "05_after_submit"))

            # Check for success signals
            success_texts = [
                "application submitted", "thank you for applying",
                "successfully applied", "application received",
                "we have received", "your application has been",
            ]
            for text in success_texts:
                if page.locator(f"text={text}").count():
                    self._record(job, "SUCCESS", "")
                    return {"status": "SUCCESS", "job": job, "screenshots": screenshots}

            self._record(job, "REQUIRES_MANUAL_ACTION", "Generic handler: could not confirm submission")
            return {
                "status": "REQUIRES_MANUAL_ACTION",
                "error": "Generic handler: could not confirm submission",
                "job": job,
                "screenshots": screenshots,
            }

        except Exception as exc:
            log.error(f"[GENERIC] Error: {exc}")
            screenshots.append(self._save_screenshot(page, title, "99_error"))
            self._record(job, "FAILED", str(exc))
            return {"status": "FAILED", "error": str(exc), "job": job, "screenshots": screenshots}
