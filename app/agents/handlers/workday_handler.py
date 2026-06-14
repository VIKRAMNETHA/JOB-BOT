"""Workday Handler — Phase 3 stub.

Workday ATS URLs typically look like:
    https://{company}.wd{number}.myworkdayjobs.com/...

Workday is the hardest platform due to heavy JS, custom dropdowns,
and multi-page application flows. This is a minimal stub for Phase 3.
"""

from typing import Dict, Any
from app.utils.logger import log
from app.agents.handlers.base import BaseHandler
from app.agents.form_engine import fill_form, upload_resume


class WorkdayHandler(BaseHandler):
    PLATFORM = "workday"

    def apply(self, job: Dict[str, Any], page, profile: Dict[str, Any]) -> Dict[str, Any]:
        url = job.get("url", "")
        title = job.get("title", "Unknown")
        log.info(f"[WORKDAY] Starting application for: {title}")

        screenshots: list = []
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(5000)
            screenshots.append(self._save_screenshot(page, title, "01_loaded"))

            # Workday often requires account creation / login first
            from app.agents.account_manager import ensure_authenticated
            ensure_authenticated(page, self.PLATFORM, profile)
            screenshots.append(self._save_screenshot(page, title, "02_after_auth"))

            # Workday uses custom UI components — generic form engine may not work well
            filled = fill_form(page, profile, skip_unknown=False)
            log.info(f"[WORKDAY] Filled fields (best effort): {filled}")
            screenshots.append(self._save_screenshot(page, title, "03_form_filled"))

            resume = profile.get("resume_path", "")
            if resume:
                upload_resume(page, resume)
                screenshots.append(self._save_screenshot(page, title, "04_resume_uploaded"))

            # Try clicking next/continue/submit
            for btn_text in ["Submit", "Next", "Continue", "Apply"]:
                btn = page.locator(f"button:has-text('{btn_text}')").first
                if btn.count() and btn.is_visible():
                    btn.click()
                    page.wait_for_timeout(3000)
                    break

            screenshots.append(self._save_screenshot(page, title, "05_after_submit"))

            # Workday success detection is unreliable
            self._record(job, "REQUIRES_MANUAL_ACTION", "Workday requires manual handling (Phase 3)")
            return {
                "status": "REQUIRES_MANUAL_ACTION",
                "error": "Workday requires manual handling (Phase 3)",
                "job": job,
                "screenshots": screenshots,
            }

        except Exception as exc:
            log.error(f"[WORKDAY] Error: {exc}")
            screenshots.append(self._save_screenshot(page, title, "99_error"))
            self._record(job, "FAILED", str(exc))
            return {"status": "FAILED", "error": str(exc), "job": job, "screenshots": screenshots}
