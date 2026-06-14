"""LinkedIn Handler — Easy Apply application flow.

Phase 1: fully implemented.
Uses the search-results-page approach for reliable Easy Apply detection.
"""

from pathlib import Path
from typing import Dict, Any
from urllib.parse import quote

from app.config.settings import settings
from app.utils.logger import log
from app.services.application_tracker import record_application, is_already_applied
from app.services.question_resolver import QuestionResolver
from app.agents.handlers.base import BaseHandler
from app.utils.paths import LINKEDIN_SESSION_FILE

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None

SESSION_FILE = str(LINKEDIN_SESSION_FILE)
RESUME = settings.RESUME_PATH


class LinkedInHandler(BaseHandler):
    PLATFORM = "linkedin"

    # ── Helper methods ─────────────────────────────────────────────────────

    def _save_debug(self, page, job_title: str, step: str) -> str:
        try:
            Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
            tsafe = quote(job_title.replace(" ", "_"))[:30] if job_title else "unknown"
            path = f"screenshots/applications/linkedin_{tsafe}_{step}.png"
            page.screenshot(path=path)
            log.info(f"[SCREENSHOT] {path}")
            return path
        except Exception:
            return ""

    def _has_easy_apply(self, page) -> bool:
        """Detect Easy Apply button with retries, scroll, and multiple strategies."""
        for attempt in range(4):
            # Strategy 1: JS scan all buttons and links
            found = page.evaluate("""
                () => {
                    const els = document.querySelectorAll('button, a');
                    for (const el of els) {
                        const text = (el.innerText || '').trim();
                        const aria = (el.getAttribute('aria-label') || '').trim();
                        if (text.includes('Easy Apply') || aria.includes('Easy Apply')) return true;
                    }
                    return false;
                }
            """)
            if found:
                return True

            # Strategy 2: Playwright locator with wait_for (handles React lazy render)
            for selector in [
                "button[aria-label*='Easy Apply' i]",
                "button:has-text('Easy Apply')",
                "a:has-text('Easy Apply')",
                "[data-test-id='easy-apply-button']",
                ".jobs-apply-button--top-card",
            ]:
                try:
                    loc = page.locator(selector).first
                    loc.wait_for(timeout=3000)
                    return True
                except Exception:
                    pass

            # Trigger lazy rendering
            page.evaluate("window.scrollBy(0, 300)")
            page.wait_for_timeout(2000)

        return False

    def _click_easy_apply(self, page, job_title: str = "") -> bool:
        """Click Easy Apply button with strict verification.

        Rules:
        1. Only click if button text/aria-label contains "Easy Apply"
        2. NEVER click "Saved", "Save", "Follow", "Share"
        3. Verify modal opens after click
        4. Screenshot before and after
        """
        tsafe = job_title.replace(" ", "_")[:30] if job_title else "unknown"

        # ── Step 1: Find candidate buttons ─────────────────────────────
        candidates = page.evaluate("""
            () => {
                const results = [];
                const selectors = [
                    '.jobs-apply-button--top-card',
                    '.jobs-apply-button',
                    'button.jobs-apply-button',
                    '[data-test-id="easy-apply-button"]',
                    'button[aria-label*="Easy Apply" i]',
                ];
                for (const sel of selectors) {
                    const el = document.querySelector(sel);
                    if (el && el.offsetParent !== null) {
                        const text = (el.innerText || el.textContent || '').trim();
                        const aria = (el.getAttribute('aria-label') || '').trim();
                        const cls = (el.className || '').trim();
                        results.push({selector: sel, text, aria, className: cls});
                    }
                }
                // Also scan all buttons for "Easy Apply"
                const allBtns = document.querySelectorAll('button, a');
                for (const el of allBtns) {
                    if (el.offsetParent === null) continue;
                    const text = (el.innerText || el.textContent || '').trim();
                    const aria = (el.getAttribute('aria-label') || '').trim();
                    if ((text.includes('Easy Apply') || aria.includes('Easy Apply')) &&
                        !text.includes('Saved') && !text.includes('Save') &&
                        !text.includes('Follow') && !text.includes('Share')) {
                        const cls = (el.className || '').trim();
                        results.push({selector: 'scan', text, aria, className: cls});
                    }
                }
                return results;
            }
        """)

        if not candidates:
            log.error("[LINKEDIN] No Easy Apply button candidate found")
            return False

        # ── Step 2: Pick the best candidate ────────────────────────────
        best = None
        for c in candidates:
            text = (c.get("text") or "").strip()
            aria = (c.get("aria") or "").strip()
            combined = f"{text} {aria}".lower()

            # STRICT: reject anything with forbidden words
            if any(bad in combined for bad in ["saved", "save", "follow", "share"]):
                log.warning(f"[LINKEDIN] REJECTED candidate (contains forbidden word): text='{text}', aria='{aria}'")
                continue

            # Must contain "Easy Apply"
            if "easy apply" not in combined:
                continue

            # Prefer exact match
            if text == "Easy Apply" or aria == "Easy Apply":
                best = c
                break
            if "Easy Apply" in text or "Easy Apply" in aria:
                best = c
                break

        if not best:
            log.error(f"[LINKEDIN] No valid Easy Apply button after filtering. Candidates: {len(candidates)}")
            return False

        btn_text = best.get("text", "")
        btn_aria = best.get("aria", "")
        btn_class = best.get("className", "")
        btn_sel = best.get("selector", "")
        log.info(f"[LINKEDIN] [EASY APPLY BUTTON] Text='{btn_text}' | Aria='{btn_aria}' | Class='{btn_class}' | Selector='{btn_sel}'")

        # ── Step 3: Screenshot BEFORE click ──────────────────────────
        try:
            Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
            page.screenshot(path=f"screenshots/applications/linkedin_{tsafe}_01_before_easy_apply_click.png")
        except Exception:
            pass

        # ── Step 4: Click via Playwright ─────────────────────────────
        clicked = False
        try:
            if btn_sel and btn_sel != "scan":
                loc = page.locator(btn_sel).first
            else:
                # Use text-based locator
                loc = page.locator(f"button:has-text('Easy Apply')").first

            if loc.count() and loc.is_visible():
                loc.scroll_into_view_if_needed()
                loc.click(force=True)
                clicked = True
                log.info("[LINKEDIN] [EASY APPLY] Clicked via Playwright locator")
        except Exception as exc:
            log.warning(f"[LINKEDIN] Playwright click failed: {exc}")

        # Fallback: JS click
        if not clicked:
            try:
                page.evaluate("""
                    () => {
                        const selectors = [
                            '.jobs-apply-button--top-card',
                            '.jobs-apply-button',
                            'button.jobs-apply-button',
                            'button[aria-label*="Easy Apply" i]'
                        ];
                        for (const sel of selectors) {
                            const el = document.querySelector(sel);
                            if (el && el.offsetParent !== null) {
                                el.click(); return 'clicked';
                            }
                        }
                        // Scan all buttons
                        const btns = document.querySelectorAll('button, a');
                        for (const b of btns) {
                            const txt = (b.innerText || '').trim();
                            const aria = (b.getAttribute('aria-label') || '').trim();
                            if ((txt === 'Easy Apply' || aria === 'Easy Apply') && b.offsetParent !== null) {
                                b.click(); return 'clicked';
                            }
                        }
                        return 'not-found';
                    }
                """)
                clicked = True
                log.info("[LINKEDIN] [EASY APPLY] Clicked via JS fallback")
            except Exception as exc:
                log.error(f"[LINKEDIN] JS click fallback failed: {exc}")

        if not clicked:
            return False

        page.wait_for_timeout(3000)

        # ── Step 5: Screenshot AFTER click ───────────────────────────
        try:
            page.screenshot(path=f"screenshots/applications/linkedin_{tsafe}_03_after_apply_click.png")
        except Exception:
            pass

        # ── Step 6: Verify modal opened ────────────────────────────────
        try:
            modal = page.locator('[role="dialog"], .artdeco-modal, .jobs-easy-apply-modal')
            if modal.count() and modal.is_visible():
                log.info("[LINKEDIN] [EASY APPLY] Modal confirmed open ✓")
                return True
            else:
                log.warning("[LINKEDIN] [EASY APPLY] Modal NOT detected after click")
                # Give it one more second
                page.wait_for_timeout(2000)
                if modal.count() and modal.is_visible():
                    log.info("[LINKEDIN] [EASY APPLY] Modal appeared after delay ✓")
                    return True
                return False
        except Exception as exc:
            log.warning(f"[LINKEDIN] Modal verification error: {exc}")
            return False

    def _click_modal_button(self, page) -> str:
        """Find and click the primary action button in the Easy Apply modal.
        Returns: 'submit' | 'next' | 'review' | '' (none found)
        """
        # Strategy 1: JS scan inside modal — log ALL buttons found
        result = page.evaluate("""
            () => {
                const modal = document.querySelector('[role="dialog"], .artdeco-modal, .jobs-easy-apply-modal, .artdeco-modal__content');
                if (!modal) return {action: 'no-modal', buttons: []};
                const btns = Array.from(modal.querySelectorAll('button, input[type="submit"]'));
                const btnInfo = btns.map(b => ({
                    text: (b.innerText || '').trim(),
                    aria: (b.getAttribute('aria-label') || '').trim(),
                    disabled: b.disabled,
                    class: b.className
                }));
                for (const b of btns) {
                    const aria = (b.getAttribute('aria-label') || '').trim().toLowerCase();
                    const text = (b.innerText || '').trim().toLowerCase();
                    if (aria.includes('submit') || text.includes('submit application') || text.includes('send application') || text === 'submit' || text === 'apply') {
                        b.click(); return {action: 'submit', buttons: btnInfo};
                    }
                    if (aria.includes('review') || text.includes('review') || text === 'review your application') {
                        b.click(); return {action: 'review', buttons: btnInfo};
                    }
                    if (text.includes('next') || text.includes('continue') || text.includes('save') || text.includes('done') || text === 'next') {
                        b.click(); return {action: 'next', buttons: btnInfo};
                    }
                }
                return {action: '', buttons: btnInfo};
            }
        """)
        action = result.get("action", "") if isinstance(result, dict) else result
        buttons = result.get("buttons", []) if isinstance(result, dict) else []

        if buttons:
            log.info(f"[LINKEDIN] Modal buttons found: {len(buttons)}")
            for b in buttons:
                log.info(f"  - text='{b.get('text', '')}' aria='{b.get('aria', '')}' disabled={b.get('disabled')}")

        if action and action not in ("no-modal", ""):
            log.info(f"[LINKEDIN] Clicked modal button via JS: {action}")
            return action

        # Strategy 2: Playwright locator fallback with expanded patterns
        # Scoped to modal to avoid matching buttons outside the apply form
        modal_prefix = '[role="dialog"] '
        expanded_patterns = [
            (f"{modal_prefix}button:has-text('Submit application')", "submit"),
            (f"{modal_prefix}button[aria-label*='Submit application']", "submit"),
            (f"{modal_prefix}button:has-text('Send application')", "submit"),
            (f"{modal_prefix}button:has-text('Submit')", "submit"),
            (f"{modal_prefix}button:has-text('Apply')", "submit"),
            (f"{modal_prefix}button:has-text('Review')", "review"),
            (f"{modal_prefix}button[aria-label*='Review']", "review"),
            (f"{modal_prefix}button:has-text('Next')", "next"),
            (f"{modal_prefix}button:has-text('Continue')", "next"),
            (f"{modal_prefix}button:has-text('Save')", "next"),
            (f"{modal_prefix}button:has-text('Done')", "next"),
            (f"{modal_prefix}button[type='submit']", "submit"),
            (f"{modal_prefix}button.artdeco-button--primary", "next"),
            (f"{modal_prefix}button.artdeco-button--2", "next"),
            # Fallbacks without modal scope (in case modal selector doesn't match)
            ("button:has-text('Submit application')", "submit"),
            ("button:has-text('Review')", "review"),
            ("button:has-text('Next')", "next"),
        ]

        for sel, act in expanded_patterns:
            try:
                loc = page.locator(sel).first
                if loc.count() and loc.is_visible() and loc.is_enabled():
                    loc.click(force=True)
                    log.info(f"[LINKEDIN] Clicked modal button via Playwright: {act} ({sel})")
                    return act
            except Exception:
                pass

        # Strategy 3: Fallback — click the last visible primary button in modal footer
        try:
            footer_btn = page.locator('[role="dialog"] button.artdeco-button--primary, .artdeco-modal button.artdeco-button--primary, .artdeco-modal__actionbar button').last
            if footer_btn.count() and footer_btn.is_visible() and footer_btn.is_enabled():
                footer_btn.click(force=True)
                log.info("[LINKEDIN] Clicked fallback modal footer button")
                return "next"
        except Exception:
            pass

        log.warning("[LINKEDIN] No modal navigation button found")
        return ""

    def _dismiss_interruptions(self, page) -> int:
        """Dismiss all known LinkedIn popups, banners, prompts, and blockers.

        Returns number of items dismissed.
        """
        dismissed = 0

        # 1. "Continue applying" / "Resume application" prompt
        for btn_text in ["Continue applying", "Resume application", "Continue", "Yes, continue"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    btn.first.click(force=True)
                    page.wait_for_timeout(500)
                    log.info(f"[LINKEDIN] Dismissed: '{btn_text}' prompt")
                    dismissed += 1
            except Exception:
                pass

        # 2. "Verify website" / "Verify you're a human" / CAPTCHA-like prompts
        for text in ["Verify", "I'm not a robot", "Security check", "Confirm"]:
            try:
                if page.locator(f"text={text}").count():
                    log.warning(f"[LINKEDIN] SECURITY CHECK DETECTED: '{text}' — pausing for 10s then attempting continue")
                    page.wait_for_timeout(10000)
                    # Try to find any continue/close button
                    for close_text in ["Close", "Dismiss", "Skip", "Continue"]:
                        close_btn = page.locator(f"button:has-text('{close_text}')")
                        if close_btn.count() and close_btn.is_visible():
                            close_btn.first.click(force=True)
                            dismissed += 1
                            break
            except Exception:
                pass

        # 3. "Add to profile" / "Update profile" prompts
        for btn_text in ["Not now", "Skip", "Dismiss", "No thanks"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    btn.first.click(force=True)
                    page.wait_for_timeout(300)
                    dismissed += 1
            except Exception:
                pass

        # 4. Cookie consent banner
        try:
            cookie_btns = page.locator("button:has-text('Accept'), button:has-text('Agree'), button:has-text('OK')").all()
            for btn in cookie_btns:
                if btn.is_visible():
                    parent = btn.evaluate("el => el.closest('[class*=cookie], [class*=consent], [id*=cookie]')")
                    if parent:
                        btn.click(force=True)
                        page.wait_for_timeout(300)
                        dismissed += 1
        except Exception:
            pass

        # 5. Generic modals/overlays (not the apply modal)
        try:
            overlays = page.locator('.artdeco-modal, [role="dialog"]').all()
            for ov in overlays:
                try:
                    title = ov.evaluate("el => el.querySelector('h2, h3, .artdeco-modal__header')?.innerText || ''") or ""
                    title_lower = title.lower()
                    # Only dismiss non-apply modals
                    if any(bad in title_lower for bad in ["verify", "security", "add to profile", "update", "premium"]):
                        close = ov.locator("button[aria-label='Dismiss'], button.artdeco-modal__dismiss").first
                        if close.count() and close.is_visible():
                            close.click(force=True)
                            dismissed += 1
                except Exception:
                    pass
        except Exception:
            pass

        # 6. "Still interested?" / "Follow company" prompts
        for btn_text in ["Not interested", "Skip", "Maybe later"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    btn.first.click(force=True)
                    page.wait_for_timeout(300)
                    dismissed += 1
            except Exception:
                pass

        # 7. "Sign in to track" / login prompts (should not happen with session but just in case)
        try:
            signin_modal = page.locator("text='Sign in to track'", has_text="Sign in")
            if signin_modal.count():
                close = page.locator("button[aria-label='Dismiss']")
                if close.count():
                    close.first.click(force=True)
                    dismissed += 1
        except Exception:
            pass

        if dismissed:
            log.info(f"[LINKEDIN] Dismissed {dismissed} interruptions/popups")
        return dismissed

    def _is_success(self, page) -> bool:
        """Detect LinkedIn application submission success."""
        texts = [
            "Application sent",
            "Your application has been submitted",
            "successfully applied",
            "thank you for applying",
            "we have received your application",
        ]
        for t in texts:
            try:
                if page.locator(f"text={t}").count():
                    return True
            except Exception:
                pass
        # LinkedIn shows a dismiss button after successful submission
        try:
            if page.locator("button[aria-label='Dismiss']").count():
                return True
        except Exception:
            pass
        # Check if we're back on the job page (modal closed after success)
        try:
            if page.locator("button[aria-label*='Easy Apply' i]").count():
                # Easy Apply button visible again means modal closed
                # But could also mean modal never opened — check for absence of modal
                modal = page.locator('[role="dialog"], .artdeco-modal')
                if not modal.count():
                    return True
        except Exception:
            pass
        return False

    def _upload_resume(self, page) -> bool:
        if not Path(RESUME).exists():
            log.warning(f"[LINKEDIN] Resume not found: {RESUME}")
            return False
        try:
            inp = page.locator('input[type="file"]')
            if inp.count():
                inp.set_input_files(RESUME)
                page.wait_for_timeout(2000)
                log.info("[LINKEDIN] [RESUME UPLOADED]")
                return True
        except Exception as exc:
            log.warning(f"[LINKEDIN] Resume upload error: {exc}")
        return False

    def _fill_common_fields(self, page, profile: Dict[str, Any]):
        """Fill all form fields using the deterministic Question Resolver."""
        resolver = QuestionResolver(page)

        # STEP A: Fill all questions on the current form page
        stats = resolver.fill_form()

        # STEP B: Validate required fields before proceeding
        is_ready, issues = resolver.verify_ready()
        if not is_ready:
            log.warning(f"[LINKEDIN] Form NOT ready: {issues}")

        log.info(f"[LINKEDIN] [FIELDS FILLED] {stats['filled']}/{stats['total']} via Resolver, unresolved={stats['unresolved']}")

    def _find_and_click_from_search(self, page, job: Dict[str, Any]) -> bool:
        """Fallback: find job in search results, click card, check detail panel for Easy Apply.

        Returns True if Easy Apply was found and clicked in the detail panel.
        """
        from urllib.parse import quote
        title = job.get("title", "")
        company = job.get("company", "")
        if not title:
            return False

        try:
            q = quote(title)
            search_url = f"https://www.linkedin.com/jobs/search/?keywords={q}&f_AL=true"
            log.info(f"[LINKEDIN] Fallback search URL: {search_url}")
            page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(6000)

            # Find job card by title
            for attempt in range(3):
                found = page.evaluate(f"""
                    () => {{
                        const cards = document.querySelectorAll('[data-job-id]');
                        for (const card of cards) {{
                            const titleEl = card.querySelector('a strong, h3 a, a span, a');
                            const cardTitle = titleEl ? titleEl.innerText.trim() : '';
                            if (cardTitle.toLowerCase().includes("{title.lower()[:20]}")) {{
                                titleEl.click();
                                return 'clicked';
                            }}
                        }}
                        return 'not-found';
                    }}
                """)
                if found == "clicked":
                    page.wait_for_timeout(4000)
                    # Now check detail panel for Easy Apply
                    if self._has_easy_apply(page):
                        log.info("[LINKEDIN] [FALLBACK] Easy Apply found in detail panel")
                        return True
                    return False

                page.evaluate("window.scrollBy(0, 400)")
                page.wait_for_timeout(2000)

            return False
        except Exception as exc:
            log.warning(f"[LINKEDIN] Fallback search failed: {exc}")
            return False

    # ── Main apply method ────────────────────────────────────────────────────

    def apply(self, job: Dict[str, Any], page, profile: Dict[str, Any]) -> Dict[str, Any]:
        title = job.get("title", "Unknown")
        company = job.get("company", "Unknown")
        url = job.get("url", "")
        screenshots: list = []

        if not url:
            return {"status": "SKIPPED", "error": "No URL", "job": job, "screenshots": screenshots}

        if is_already_applied(url, company=company, title=title):
            log.info(f"[LINKEDIN] [SKIP] Already applied: {title} @ {company}")
            return {"status": "SKIPPED", "error": "Already applied", "job": job, "screenshots": screenshots}

        log.info("=" * 60)
        log.info(f"[LINKEDIN] [JOB FOUND] {title} @ {company}")
        log.info(f"[LINKEDIN] [JOB QUEUED] {url}")
        log.info("=" * 60)

        try:
            # STEP 1: Open job page with retry
            log.info("[LINKEDIN] [STEP 1] Opening job page...")
            if not url.startswith("http"):
                url = "https://www.linkedin.com" + url

            # Retry page load up to 3 times (handles network drops / timeouts)
            loaded = False
            for attempt in range(3):
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    loaded = True
                    break
                except Exception as nav_err:
                    err_str = str(nav_err).lower()
                    if "err_internet_disconnected" in err_str or "timeout" in err_str:
                        log.warning(f"[LINKEDIN] Network error on attempt {attempt+1}, retrying in 5s...")
                        page.wait_for_timeout(5000)
                    else:
                        raise
            if not loaded:
                log.error("[LINKEDIN] [FAIL] Could not load job page after 3 attempts")
                self._record(job, "FAILED", "Network error — could not load page")
                return {"status": "FAILED", "error": "Network error — could not load page", "job": job, "screenshots": screenshots}

            page.wait_for_timeout(8000)
            # Scroll to trigger React lazy rendering of the apply button
            page.evaluate("window.scrollBy(0, 400)")
            page.wait_for_timeout(3000)
            log.info(f"[LINKEDIN] [STEP 1] Page loaded: {page.url}")
            screenshots.append(self._save_debug(page, title, "01_before_apply"))

            # Dismiss any popups/banners on the job page
            self._dismiss_interruptions(page)

            # STEP 2: Detect Easy Apply
            log.info("[LINKEDIN] [STEP 2] Detecting Easy Apply...")
            if not self._has_easy_apply(page):
                log.info("[LINKEDIN] Direct URL has no Easy Apply — trying search-results fallback...")
                # Fallback: navigate to search results, click job card, check detail panel
                if not self._find_and_click_from_search(page, job):
                    log.info("[LINKEDIN] [SKIP] No Easy Apply button (direct + fallback)")
                    self._record(job, "SKIPPED", "No Easy Apply button")
                    screenshots.append(self._save_debug(page, title, "02_no_easy_apply"))
                    return {"status": "SKIPPED", "error": "No Easy Apply button", "job": job, "screenshots": screenshots}
            log.info("[LINKEDIN] [EASY APPLY FOUND]")

            # STEP 3: Click Easy Apply
            log.info("[LINKEDIN] [STEP 3] Clicking Easy Apply...")
            if not self._click_easy_apply(page, job_title=title):
                log.error("[LINKEDIN] [FAIL] Could not click Easy Apply")
                self._record(job, "FAILED", "Easy Apply click failed")
                return {"status": "FAILED", "error": "Easy Apply click failed", "job": job, "screenshots": screenshots}
            page.wait_for_timeout(4000)
            log.info("[LINKEDIN] [APPLY CLICKED]")
            screenshots.append(self._save_debug(page, title, "03_after_apply_click"))

            # Dismiss any post-click popups (Continue applying, Verify, etc.)
            self._dismiss_interruptions(page)

            # STEP 4: Resume upload
            log.info("[LINKEDIN] [STEP 4] Checking resume upload...")
            self._upload_resume(page)
            screenshots.append(self._save_debug(page, title, "04_after_resume"))

            # STEP 5: Fill fields using Q&A engine
            log.info("[LINKEDIN] [STEP 5] Filling required fields with Q&A engine...")
            self._fill_common_fields(page, profile)

            # STEP 6: Multi-step navigation with per-step field filling & validation
            log.info("[LINKEDIN] [STEP 6] Navigating application form...")
            step_result = "FAILED"
            step_error = ""
            for step in range(8):
                page.wait_for_timeout(2000)

                # Dismiss any interruptions that appeared mid-flow
                self._dismiss_interruptions(page)

                # Re-fill fields on each step (new questions may appear)
                self._fill_common_fields(page, profile)

                btn = self._click_modal_button(page)
                if btn == "submit":
                    # Pre-submission validation using QuestionResolver
                    resolver2 = QuestionResolver(page)
                    stats2 = resolver2.fill_form()  # One last attempt to fill any new questions
                    is_ready2, issues2 = resolver2.verify_ready()
                    if not is_ready2:
                        log.warning(f"[LINKEDIN] [VALIDATION] Submit blocked — {issues2}")
                        step_result = "REQUIRES_MANUAL_ACTION"
                        step_error = f"Form not ready: {', '.join(str(i) for i in issues2[:2])}"
                        screenshots.append(self._save_debug(page, title, "05_validation_fail"))
                        break

                    page.wait_for_timeout(3000)
                    screenshots.append(self._save_debug(page, title, "05_before_submit"))
                    if self._is_success(page):
                        log.info("[LINKEDIN] [APPLICATION SUBMITTED]")
                        step_result = "SUCCESS"
                    else:
                        step_result = "FAILED"
                        step_error = "No success confirmation"
                    screenshots.append(self._save_debug(page, title, "06_after_submit"))
                    break
                elif btn == "review":
                    # After clicking Review, wait for transition to Submit step
                    page.wait_for_timeout(4000)
                    # Check if we now see Submit
                    submit_btn = page.locator('button:has-text("Submit application"), button:has-text("Submit")').first
                    if submit_btn.count() and submit_btn.is_visible():
                        log.info("[LINKEDIN] Review step complete — Submit button now visible")
                    else:
                        log.warning("[LINKEDIN] Clicked Review but Submit button not appearing — possible validation error")
                        # Take debug screenshot
                        screenshots.append(self._save_debug(page, title, f"04_review_stuck_step{step}"))
                elif btn == "":
                    if self._is_success(page):
                        log.info("[LINKEDIN] [APPLICATION SUBMITTED]")
                        step_result = "SUCCESS"
                    else:
                        step_result = "REQUIRES_MANUAL_ACTION"
                        step_error = "No navigation button"
                    break

            # Dismiss modal
            try:
                dismiss = page.locator("button[aria-label='Dismiss']")
                if dismiss.count() and dismiss.is_visible():
                    dismiss.click()
                    page.wait_for_timeout(1000)
            except Exception:
                pass

            # Capture proof
            conf = self._capture_confirmation(page) if step_result == "SUCCESS" else {"confirmation_url": "", "confirmation_title": ""}
            self._record(job, status=step_result, error=step_error,
                         screenshots=screenshots, confirmation_url=conf.get("confirmation_url", ""))
            log.info(f"[LINKEDIN] [RESULT] {step_result} for {title}")
            return {"status": step_result, "error": step_error, "job": job, "screenshots": screenshots, "confirmation_url": conf.get("confirmation_url", "")}

        except Exception as exc:
            log.error(f"[LINKEDIN] [FAIL] Exception: {exc}")
            screenshots.append(self._save_debug(page, title, "99_error"))
            self._record(job, "FAILED", str(exc), screenshots=screenshots)
            return {"status": "FAILED", "error": str(exc), "job": job, "screenshots": screenshots}
