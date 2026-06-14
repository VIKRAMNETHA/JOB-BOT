"""Debug script: search Naukri, open first job, apply with full logging."""

from pathlib import Path
from app.config.settings import settings
from app.utils.logger import log

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None

SESSION_FILE = "storage/naukri_session.json"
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
    log.info("NAUKRI APPLY DEBUG")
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

        # STEP 1: Search Naukri
        search_url = "https://www.naukri.com/ai-engineer-jobs-in-hyderabad"
        log.info(f"STEP 1: Searching Naukri: {search_url}")
        page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(6000)
        save_ss(page, "naukri_01_search_results")
        save_html(page, "naukri_01_search_results")

        # STEP 2: Extract first job
        log.info("STEP 2: Extracting first job...")
        jobs = page.evaluate("""
            () => {
                const cards = document.querySelectorAll('[data-job-id], .jobTuple, .srp-jobtuple-wrapper');
                const results = [];
                for (const card of cards) {
                    let titleEl = card.querySelector('a.title');
                    if (!titleEl) titleEl = card.querySelector('.title a');
                    if (!titleEl) titleEl = card.querySelector('h2 a');
                    if (!titleEl) titleEl = card.querySelector('a[href*="/job-listings/"]');
                    if (!titleEl) titleEl = card.querySelector('a');

                    let companyEl = card.querySelector('.subTitle');
                    if (!companyEl) companyEl = card.querySelector('[class*="company"]');

                    if (titleEl && titleEl.href) {
                        results.push({
                            title: titleEl.innerText.trim(),
                            company: companyEl ? companyEl.innerText.trim() : '',
                            url: titleEl.href
                        });
                    }
                }
                return results;
            }
        """)
        log.info(f"Found {len(jobs)} jobs")
        if not jobs:
            log.error("No jobs found")
            browser.close()
            return

        job = jobs[0]
        log.info(f"First job: {job['title']} @ {job['company']}")
        log.info(f"Job URL: {job['url']}")

        # STEP 3: Open job detail page
        log.info("STEP 3: Opening job detail page...")
        page.goto(job["url"], wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(5000)
        log.info(f"Current URL: {page.url}")
        save_ss(page, "naukri_03_job_page")
        save_html(page, "naukri_03_job_page")

        # STEP 4: Find Apply button
        log.info("STEP 4: Looking for Apply button...")
        for selector in [
            "button:has-text('Apply')",
            "a:has-text('Apply')",
            "button[class*='apply']",
            "a[class*='apply']",
        ]:
            btn = page.locator(selector)
            count = btn.count()
            log.info(f"Selector '{selector}' count: {count}")
            if count:
                log.info(f"Apply button found — clicking via {selector}")
                btn.first.click()
                break
        else:
            # Try JS
            result = page.evaluate("""
                () => {
                    const btns = document.querySelectorAll('button, a');
                    for (const b of btns) {
                        const text = (b.innerText || '').trim().toLowerCase();
                        if (text === 'apply' || text.includes('apply now')) {
                            b.click();
                            return 'clicked: ' + text;
                        }
                    }
                    return 'not-found';
                }
            """)
            log.info(f"JS apply search: {result}")
            if result == 'not-found':
                log.error("No Apply button found")
                save_ss(page, "naukri_04_no_apply")
                browser.close()
                return

        page.wait_for_timeout(4000)
        log.info("STEP 5: After clicking Apply")
        save_ss(page, "naukri_05_after_apply_click")
        save_html(page, "naukri_05_after_apply_click")

        # STEP 6: Check for login prompt
        current_url = page.url
        log.info(f"Current URL after apply click: {current_url}")
        if "login" in current_url.lower():
            log.error("Redirected to login page — session expired")
            save_ss(page, "naukri_06_login_redirect")
            browser.close()
            return

        # STEP 7: Resume upload
        log.info("STEP 7: Looking for resume upload field...")
        file_input = page.locator('input[type="file"]')
        file_count = file_input.count()
        log.info(f"File input count: {file_count}")
        if file_count:
            if Path(RESUME).exists():
                log.info(f"Uploading resume: {RESUME}")
                file_input.set_input_files(RESUME)
                page.wait_for_timeout(3000)
                log.info("Resume upload completed")
                save_ss(page, "naukri_07_after_resume_upload")
            else:
                log.error(f"Resume not found: {RESUME}")
        else:
            log.info("No file input found")

        # STEP 8: Fill common fields
        log.info("STEP 8: Filling common fields...")
        filled = []
        # Notice period
        if settings.NOTICE_PERIOD:
            labels = page.locator("label").all()
            for lbl in labels:
                try:
                    if "notice" in lbl.inner_text().lower():
                        for_attr = lbl.get_attribute("for")
                        if for_attr:
                            inp = page.locator(f"#{for_attr}")
                            if inp.count():
                                inp.fill(settings.NOTICE_PERIOD)
                                filled.append("notice_period")
                                break
                except Exception:
                    pass
        if filled:
            log.info(f"Filled fields: {filled}")

        # STEP 9: Multi-step loop
        log.info("STEP 9: Starting multi-step loop...")
        for step in range(5):
            page.wait_for_timeout(2000)
            save_ss(page, f"naukri_09_step_{step}_before")

            # Check for success
            success = page.evaluate("""
                () => {
                    const texts = ['successfully applied', 'application sent', 'applied successfully', 'thank you'];
                    for (const t of texts) {
                        if (document.body.innerText.toLowerCase().includes(t)) return t;
                    }
                    return '';
                }
            """)
            if success:
                log.info(f"SUCCESS detected: '{success}'")
                save_ss(page, f"naukri_09_step_{step}_success")
                break

            # Check for errors
            errors = page.evaluate("""
                () => {
                    const errs = document.querySelectorAll('[class*="error"], [class*="alert"]');
                    const texts = [];
                    for (const e of errs) {
                        if (e.innerText && e.innerText.length < 200) texts.push(e.innerText.trim());
                    }
                    return texts;
                }
            """)
            if errors:
                log.warning(f"Validation errors: {errors}")

            # Try clicking navigation buttons
            clicked = False
            for btn_text in ["Submit", "Continue", "Next", "Save", "Apply"]:
                btn = page.locator(f"button:has-text('{btn_text}')")
                if btn.count() and btn.is_visible():
                    log.info(f"Clicking '{btn_text}' button")
                    btn.first.click()
                    clicked = True
                    break
            if not clicked:
                log.info("No navigation button found")
                break

            page.wait_for_timeout(2000)

        save_ss(page, "naukri_10_final_state")
        save_html(page, "naukri_10_final_state")
        log.info("Naukri debug session complete")
        browser.close()

if __name__ == "__main__":
    run()
