"""Debug script: search Easy Apply jobs, pick first, apply with full logging."""

from pathlib import Path
from app.config.settings import settings
from app.utils.logger import log

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None

SESSION_FILE = "storage/linkedin_session.json"
RESUME = settings.RESUME_PATH
DEBUG_DIR = Path("screenshots/debug")

def save_ss(page, name: str):
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    path = DEBUG_DIR / f"{name}.png"
    try:
        page.screenshot(path=str(path))
        log.info(f"[SCREENSHOT] {path}")
    except Exception as exc:
        log.error(f"Screenshot failed: {exc}")

def save_html(page, name: str):
    Path("debug/html").mkdir(parents=True, exist_ok=True)
    path = f"debug/html/{name}.html"
    try:
        Path(path).write_text(page.content(), encoding="utf-8")
        log.info(f"[HTML] {path}")
    except Exception as exc:
        log.error(f"HTML dump failed: {exc}")

def run():
    if not sync_playwright:
        log.error("Playwright not installed")
        return

    log.info("=" * 60)
    log.info("LINKEDIN EASY APPLY DEBUG")
    log.info("=" * 60)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=settings.HEADLESS,
            args=["--disable-blink-features=AutomationControlled"]
        )
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 720},
            storage_state=SESSION_FILE if Path(SESSION_FILE).exists() else None,
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = ctx.new_page()

        # STEP 1: Search for Easy Apply jobs
        search_url = "https://www.linkedin.com/jobs/search/?keywords=AI%20Engineer&f_AL=true"
        log.info(f"STEP 1: Searching Easy Apply jobs: {search_url}")
        page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(6000)
        save_ss(page, "01_search_results")
        save_html(page, "01_search_results")

        # STEP 2: Find first job with Easy Apply label
        log.info("STEP 2: Finding first Easy Apply job card...")
        job_data = page.evaluate("""
            () => {
                const cards = document.querySelectorAll('[data-job-id]');
                for (const card of cards) {
                    const linkEl = card.querySelector('a');
                    const titleEl = card.querySelector('a strong, a span, h3');
                    const companyEl = card.querySelector('[class*="company"], [class*="subtitle"]');
                    // Check if this card has Easy Apply label
                    const text = card.innerText || '';
                    const hasEasyApply = text.includes('Easy Apply');
                    if (linkEl && linkEl.href) {
                        return {
                            title: titleEl ? titleEl.innerText.trim() : '',
                            company: companyEl ? companyEl.innerText.trim() : '',
                            url: linkEl.href,
                            hasEasyApply: hasEasyApply
                        };
                    }
                }
                return null;
            }
        """)
        log.info(f"First job found: {job_data}")

        if not job_data or not job_data.get("url"):
            log.error("No job cards found in search results")
            save_ss(page, "02_no_jobs")
            browser.close()
            return

        if not job_data.get("hasEasyApply"):
            log.warning("First job does not have Easy Apply label — may still work if button exists on detail page")

        job_url = job_data["url"]
        job_title = job_data.get("title", "Unknown")
        job_company = job_data.get("company", "Unknown")
        log.info(f"Job found: {job_title} @ {job_company}")
        log.info(f"Job URL: {job_url}")

        # STEP 3: Click the first job card in the search results to open inline panel
        log.info("STEP 3: Clicking first job card to open detail panel...")
        first_card = page.locator("[data-job-id]").first
        if first_card.count():
            first_card.click()
            page.wait_for_timeout(4000)
            log.info("Clicked first job card")
        else:
            log.error("Could not find first job card to click")
            browser.close()
            return

        save_ss(page, "03_after_card_click")
        save_html(page, "03_after_card_click")

        # STEP 4: Find and click Easy Apply button in the inline panel
        log.info("STEP 4: Looking for Easy Apply button in detail panel...")
        easy_apply = page.locator("button[aria-label*='Easy Apply' i]")
        count = easy_apply.count()
        log.info(f"Easy Apply button count (aria-label): {count}")

        if not count:
            easy_apply = page.locator("button:has-text('Easy Apply')")
            count = easy_apply.count()
            log.info(f"Easy Apply button count (text): {count}")

        if not count:
            has_easy_apply = page.evaluate("""
                () => {
                    const btns = document.querySelectorAll('button');
                    for (const b of btns) {
                        if (b.innerText.includes('Easy Apply')) return true;
                    }
                    return false;
                }
            """)
            log.info(f"JS scan for Easy Apply text: {has_easy_apply}")
            if has_easy_apply:
                page.evaluate("""
                    () => {
                        const btns = document.querySelectorAll('button');
                        for (const b of btns) {
                            if (b.innerText.includes('Easy Apply')) {
                                b.click();
                                return 'clicked';
                            }
                        }
                        return 'not-found';
                    }
                """)
                log.info("Clicked Easy Apply via JS")
            else:
                log.error("No Easy Apply button found in detail panel")
                save_ss(page, "04_no_easy_apply")
                save_html(page, "04_no_easy_apply")
                browser.close()
                return
        else:
            log.info("Easy Apply button found — clicking")
            easy_apply.first.click()

        page.wait_for_timeout(4000)
        log.info("STEP 5: After clicking Easy Apply")
        save_ss(page, "05_after_easy_apply_click")
        save_html(page, "05_after_easy_apply_click")

        # STEP 6: Resume upload
        log.info("STEP 6: Looking for resume upload field...")
        file_input = page.locator('input[type="file"]')
        file_count = file_input.count()
        log.info(f"File input count: {file_count}")

        if file_count:
            if Path(RESUME).exists():
                log.info(f"Uploading resume: {RESUME}")
                file_input.set_input_files(RESUME)
                page.wait_for_timeout(3000)
                log.info("Resume upload completed")
                save_ss(page, "06_after_resume_upload")
            else:
                log.error(f"Resume file not found: {RESUME}")
        else:
            log.info("No file input found — resume may already be attached or not required")

        # STEP 7: Fill phone if present
        log.info("STEP 7: Checking for phone number field...")
        phone = page.locator("input[id*='phoneNumber']")
        if phone.count() and phone.is_visible():
            log.info("Phone field found — filling")
            phone.fill("+919999999999")
            log.info("Phone filled")
            save_ss(page, "07_phone_filled")
        else:
            log.info("No phone field found")

        # STEP 8: Multi-step loop
        log.info("STEP 8: Starting multi-step application loop...")
        for step in range(8):
            page.wait_for_timeout(2000)
            save_ss(page, f"08_step_{step}_before")

            # Check for validation errors
            errors = page.evaluate("""
                () => {
                    const errs = document.querySelectorAll('[class*="error"], [aria-invalid="true"]');
                    const texts = [];
                    for (const e of errs) {
                        if (e.innerText && e.innerText.length < 200) texts.push(e.innerText.trim());
                    }
                    return texts;
                }
            """)
            if errors:
                log.warning(f"Validation errors: {errors}")

            # Check for submit
            submit_btn = page.locator("button[aria-label='Submit application']")
            if submit_btn.count() and submit_btn.is_visible():
                log.info(f"STEP 8.{step}: Submit button found — clicking")
                save_ss(page, f"08_step_{step}_before_submit")
                submit_btn.click()
                page.wait_for_timeout(4000)
                save_ss(page, f"08_step_{step}_after_submit")
                log.info("Application submitted!")
                break

            # Check for review
            review_btn = page.locator("button[aria-label='Review your application']")
            if review_btn.count() and review_btn.is_visible():
                log.info(f"STEP 8.{step}: Review button found — clicking")
                review_btn.click()
                page.wait_for_timeout(2000)
                continue

            # Check for next/continue
            next_btn = page.locator("button[aria-label='Continue to next step']")
            if next_btn.count() and next_btn.is_visible():
                log.info(f"STEP 8.{step}: Next button found — clicking")
                next_btn.click()
                page.wait_for_timeout(2000)
                continue

            # Try generic text
            for text in ["Next", "Continue", "Save"]:
                btn = page.locator(f"button:has-text('{text}')")
                if btn.count() and btn.is_visible():
                    log.info(f"STEP 8.{step}: '{text}' button found — clicking")
                    btn.click()
                    page.wait_for_timeout(2000)
                    break
            else:
                log.info(f"STEP 8.{step}: No navigation button found")
                success_texts = ["Application sent", "Your application", "successfully applied", "applied"]
                for st in success_texts:
                    if page.locator(f"text={st}").count():
                        log.info(f"SUCCESS text found: '{st}'")
                        save_ss(page, f"08_step_{step}_success")
                        browser.close()
                        return
                break

        save_ss(page, "09_final_state")
        save_html(page, "09_final_state")
        log.info("Debug session complete")
        browser.close()

if __name__ == "__main__":
    run()
