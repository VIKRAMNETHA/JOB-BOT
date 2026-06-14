"""Naukri Handler — Quick Apply / Direct Apply flow.

Phase 1: fully implemented.
Skips jobs that redirect to external websites.
"""

from pathlib import Path
from typing import Dict, Any
from urllib.parse import quote

from app.config.settings import settings
from app.utils.logger import log
from app.services.application_tracker import record_application, is_already_applied
from app.services.question_resolver import QuestionResolver
from app.agents.handlers.base import BaseHandler


class NaukriHandler(BaseHandler):
    PLATFORM = "naukri"

    def _save_debug(self, page, job_title: str, step: str) -> str:
        try:
            Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
            tsafe = quote(job_title.replace(" ", "_"))[:30] if job_title else "unknown"
            path = f"screenshots/applications/naukri_{tsafe}_{step}.png"
            page.screenshot(path=path)
            log.info(f"[SCREENSHOT] {path}")
            return path
        except Exception:
            return ""

    def _upload_resume(self, page) -> bool:
        resume = settings.RESUME_PATH
        if not Path(resume).exists():
            return False
        try:
            inp = page.locator('input[type="file"]')
            if inp.count():
                inp.set_input_files(resume)
                log.info("[NAUKRI] Resume uploaded")
                page.wait_for_timeout(2000)
                return True
        except Exception as exc:
            log.error(f"[NAUKRI] Resume upload failed: {exc}")
        return False

    def _fill_common_fields(self, page, profile: Dict[str, Any]) -> Dict[str, Any]:
        """Fill all form fields using the deterministic Question Resolver."""
        resolver = QuestionResolver(page)

        # STEP A: Fill all questions on the current form page
        stats = resolver.fill_form()

        # STEP B: Validate required fields before proceeding
        is_ready, issues = resolver.verify_ready()
        if not is_ready:
            log.warning(f"[NAUKRI] Form NOT ready: {issues}")

        log.info(f"[NAUKRI] [FIELDS FILLED] {stats['filled']}/{stats['total']} via Resolver, unresolved={stats['unresolved']}")
        return stats

    def _detect_success(self, page) -> bool:
        try:
            for text in ["successfully applied", "application sent", "applied successfully", "thank you"]:
                if page.locator(f"text={text}").count():
                    return True
            if not page.locator("button:has-text('Apply')").count():
                return True
        except Exception:
            pass
        return False

    def _detect_errors(self, page) -> list:
        errors = []
        try:
            els = page.locator("[class*='error'], [class*='alert'], [aria-invalid='true']").all()
            for el in els:
                try:
                    text = el.inner_text().strip()
                    if text and len(text) < 200:
                        errors.append(text)
                except Exception:
                    pass
        except Exception:
            pass
        return errors

    def _dismiss_interruptions(self, page) -> int:
        """Dismiss Naukri-specific popups, banners, and permission prompts.

        Returns number of items dismissed.
        """
        dismissed = 0

        # 1. Cookie consent / GDPR banner
        for btn_text in ["Accept", "Agree", "Allow", "OK", "Got it", "Dismiss"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    # Only click if it looks like a consent button
                    label = btn.first.evaluate("el => el.closest('[class*=cookie], [class*=consent], [id*=cookie], [class*=gdpr]')")
                    if label:
                        btn.first.click(force=True)
                        page.wait_for_timeout(300)
                        dismissed += 1
            except Exception:
                pass

        # 2. "Enable Location" / "Allow Location" / "Use my location" prompt
        for btn_text in ["Not Now", "Block", "Deny", "Skip", "Later", "No"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    # Check if in a location-related container
                    label = btn.first.evaluate("""
                        el => {
                            const p = el.closest('div, section, dialog');
                            const txt = p ? p.innerText.toLowerCase() : '';
                            return txt.includes('location') || txt.includes('geo') || txt.includes('enable');
                        }
                    """)
                    if label:
                        btn.first.click(force=True)
                        page.wait_for_timeout(300)
                        log.info(f"[NAUKRI] Dismissed location permission prompt via '{btn_text}'")
                        dismissed += 1
            except Exception:
                pass

        # 3. "Install Naukri App" / "Get the app" banner
        for btn_text in ["Maybe later", "Not now", "Dismiss", "X", "Close"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    parent = btn.first.evaluate("""
                        el => {
                            const p = el.closest('div, section');
                            const txt = p ? p.innerText.toLowerCase() : '';
                            return txt.includes('app') || txt.includes('download') || txt.includes('install');
                        }
                    """)
                    if parent:
                        btn.first.click(force=True)
                        page.wait_for_timeout(300)
                        dismissed += 1
            except Exception:
                pass

        # 4. Login / Sign-in prompts
        for btn_text in ["Close", "Skip", "Maybe later"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    parent = btn.first.evaluate("""
                        el => {
                            const p = el.closest('div, dialog, modal');
                            const txt = p ? p.innerText.toLowerCase() : '';
                            return txt.includes('login') || txt.includes('sign in') || txt.includes('register');
                        }
                    """)
                    if parent:
                        btn.first.click(force=True)
                        page.wait_for_timeout(300)
                        dismissed += 1
            except Exception:
                pass

        # 5. Generic overlay / modal close buttons
        try:
            close_btns = page.locator("button[class*='close'], button[aria-label='Close'], .naukri-icon-Cross").all()
            for btn in close_btns:
                if btn.is_visible():
                    btn.click(force=True)
                    page.wait_for_timeout(200)
                    dismissed += 1
        except Exception:
            pass

        if dismissed:
            log.info(f"[NAUKRI] Dismissed {dismissed} interruptions/popups")
        return dismissed

    def apply(self, job: Dict[str, Any], page, profile: Dict[str, Any]) -> Dict[str, Any]:
        title = job.get("title", "Unknown")
        company = job.get("company", "Unknown")
        url = job.get("url", "")
        screenshots: list = []

        if not url:
            return {"status": "SKIPPED", "error": "No URL", "job": job, "screenshots": screenshots}

        if is_already_applied(url, company=company, title=title):
            log.info(f"[NAUKRI] [SKIP] Already applied: {title} @ {company}")
            return {"status": "SKIPPED", "error": "Already applied", "job": job, "screenshots": screenshots}

        log.info("=" * 60)
        log.info(f"[NAUKRI] [JOB FOUND] {title} @ {company}")
        log.info(f"[NAUKRI] [JOB QUEUED] {url}")
        log.info("=" * 60)

        try:
            if not url.startswith("http"):
                url = "https://www.naukri.com" + url
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(5000)
            current_url = page.url
            log.info(f"[NAUKRI] Page loaded: {current_url}")
            screenshots.append(self._save_debug(page, title, "01_opened_job"))

            # Dismiss location permission, cookie banners, app install prompts
            self._dismiss_interruptions(page)

            # Check for external redirect (skip)
            if "naukri.com" not in current_url:
                log.info("[NAUKRI] [SKIP] External redirect detected")
                self._record(job, "SKIPPED", "External redirect")
                return {"status": "SKIPPED", "error": "External redirect", "job": job, "screenshots": screenshots}

            # Find Apply button
            apply_btn = page.locator("button:has-text('Apply')")
            if not apply_btn.count():
                apply_btn = page.locator("a:has-text('Apply')")
            if not apply_btn.count():
                apply_btn = page.locator("button[class*='apply']")
            if not apply_btn.count():
                log.info("[NAUKRI] [SKIP] No Apply button")
                self._record(job, "SKIPPED", "No Apply button")
                screenshots.append(self._save_debug(page, title, "02_no_apply_btn"))
                return {"status": "SKIPPED", "error": "No Apply button", "job": job, "screenshots": screenshots}

            log.info("[NAUKRI] Apply button found — clicking")
            apply_btn.first.click()
            page.wait_for_timeout(3000)
            log.info("[NAUKRI] Apply button clicked")
            screenshots.append(self._save_debug(page, title, "03_after_click"))

            # Multi-step form with Q&A engine field filling & validation
            step_result = "FAILED"
            step_error = ""
            for step in range(5):
                page.wait_for_timeout(2000)

                # Dismiss any new popups that appeared mid-flow
                self._dismiss_interruptions(page)

                if self._upload_resume(page):
                    screenshots.append(self._save_debug(page, title, f"04_resume_step{step}"))

                # Fill all fields using deterministic resolver
                stats = self._fill_common_fields(page, profile)
                if stats.get("filled", 0) > 0:
                    log.info(f"[NAUKRI] Auto-filled {stats['filled']} fields")

                errors = self._detect_errors(page)
                if errors:
                    log.warning(f"[NAUKRI] Validation errors: {errors}")

                if self._detect_success(page):
                    log.info(f"[NAUKRI] [SUCCESS] Application submitted for {title}")
                    step_result = "SUCCESS"
                    screenshots.append(self._save_debug(page, title, "05_success"))
                    break

                # Pre-click validation for Submit button
                for btn_text in ["Submit", "Apply"]:
                    btn = page.locator(f"button:has-text('{btn_text}')")
                    if btn.count() and btn.is_visible():
                        # Validate before final submit
                        resolver2 = QuestionResolver(page)
                        stats2 = resolver2.fill_form()
                        is_ready2, issues2 = resolver2.verify_ready()
                        if not is_ready2:
                            log.warning(f"[NAUKRI] [VALIDATION] Submit blocked — {issues2}")
                            step_result = "REQUIRES_MANUAL_ACTION"
                            step_error = f"Form not ready: {', '.join(str(i) for i in issues2[:2])}"
                            screenshots.append(self._save_debug(page, title, "05_validation_fail"))
                            clicked = False
                            break
                        btn.first.click()
                        log.info(f"[NAUKRI] Clicked '{btn_text}' button (validated)")
                        clicked = True
                        break
                else:
                    # Non-submit buttons (Next, Continue, Save)
                    clicked = False
                    for btn_text in ["Continue", "Next", "Save"]:
                        btn = page.locator(f"button:has-text('{btn_text}')")
                        if btn.count() and btn.is_visible():
                            btn.first.click()
                            log.info(f"[NAUKRI] Clicked '{btn_text}' button")
                            clicked = True
                            break

                if not clicked:
                    break

                page.wait_for_timeout(2000)

            if step_result != "SUCCESS":
                if self._detect_success(page):
                    step_result = "SUCCESS"
                else:
                    step_result = "REQUIRES_MANUAL_ACTION"
                    step_error = "Could not confirm application success"

            screenshots.append(self._save_debug(page, title, "06_final"))
            conf = self._capture_confirmation(page) if step_result == "SUCCESS" else {"confirmation_url": "", "confirmation_title": ""}
            self._record(job, status=step_result, error=step_error,
                         screenshots=screenshots, confirmation_url=conf.get("confirmation_url", ""))
            log.info(f"[NAUKRI] [RESULT] {step_result} for {title}")
            return {"status": step_result, "error": step_error, "job": job, "screenshots": screenshots, "confirmation_url": conf.get("confirmation_url", "")}

        except Exception as exc:
            log.error(f"[NAUKRI] Exception: {exc}")
            screenshots.append(self._save_debug(page, title, "99_error"))
            self._record(job, "FAILED", str(exc), screenshots=screenshots)
            return {"status": "FAILED", "error": str(exc), "job": job, "screenshots": screenshots}
