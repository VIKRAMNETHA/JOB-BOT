"""Ashby Handler — Production-ready.

Ashby ATS URLs typically look like:
    https://jobs.ashbyhq.com/{company}/{job_id}

Ashby forms: single-page form with resume + fields + submit, similar to Greenhouse.
"""

from typing import Dict, Any
from app.utils.logger import log
from app.agents.handlers.base import BaseHandler
from app.agents.form_engine import fill_form, upload_resume, find_submit_button


class AshbyHandler(BaseHandler):
    PLATFORM = "ashby"

    def _click_ashby_submit(self, page) -> bool:
        """Ashby-specific submit button detection."""
        selectors = [
            "button:has-text('Submit Application')",
            "button[type='submit']",
            "input[type='submit']",
            "button:has-text('Apply')",
            "[data-test-id='submit-application']",
        ]
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                if loc.count() and loc.is_visible():
                    loc.click()
                    return True
            except Exception:
                pass
        submit = find_submit_button(page)
        if submit:
            page.locator(submit).first.click()
            return True
        return False

    def _is_success(self, page) -> bool:
        """Check for Ashby success confirmation."""
        texts = [
            "application submitted",
            "thank you for applying",
            "successfully applied",
            "we have received",
            "your application has been",
        ]
        for t in texts:
            try:
                if page.locator(f"text={t}").count():
                    return True
            except Exception:
                pass
        return False

    def apply(self, job: Dict[str, Any], page, profile: Dict[str, Any]) -> Dict[str, Any]:
        url = job.get("url", "")
        title = job.get("title", "Unknown")
        log.info(f"[ASHBY] Starting application for: {title}")

        screenshots: list = []
        step_result = "FAILED"
        step_error = ""

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(5000)
            screenshots.append(self._save_screenshot(page, title, "01_loaded"))

            # Multi-step form loop
            for step in range(5):
                page.wait_for_timeout(2000)
                filled = fill_form(page, profile, skip_unknown=False)
                if filled:
                    log.info(f"[ASHBY] Step {step} filled: {filled}")
                    screenshots.append(self._save_screenshot(page, title, f"02_form_filled_{step}"))

                resume = profile.get("resume_path", "")
                if resume:
                    upload_resume(page, resume)

                if self._click_ashby_submit(page):
                    page.wait_for_timeout(4000)
                    screenshots.append(self._save_screenshot(page, title, "03_after_submit"))

                if self._is_success(page):
                    step_result = "SUCCESS"
                    log.info(f"[ASHBY] [SUCCESS] Application submitted for {title}")
                    break

                page.wait_for_timeout(2000)
                if self._is_success(page):
                    step_result = "SUCCESS"
                    break

            if step_result != "SUCCESS":
                step_result = "REQUIRES_MANUAL_ACTION"
                step_error = "Could not confirm submission"

            conf = self._capture_confirmation(page) if step_result == "SUCCESS" else {"confirmation_url": "", "confirmation_title": ""}
            self._record(job, status=step_result, error=step_error,
                         screenshots=screenshots, confirmation_url=conf.get("confirmation_url", ""))
            return {"status": step_result, "error": step_error, "job": job, "screenshots": screenshots, "confirmation_url": conf.get("confirmation_url", "")}

        except Exception as exc:
            log.error(f"[ASHBY] Error: {exc}")
            screenshots.append(self._save_screenshot(page, title, "99_error"))
            self._record(job, "FAILED", str(exc), screenshots=screenshots)
            return {"status": "FAILED", "error": str(exc), "job": job, "screenshots": screenshots}
