from pathlib import Path

from app.config.settings import settings
from app.utils.logger import log
from app.utils.paths import LINKEDIN_SESSION_FILE

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None


SESSION_FILE = LINKEDIN_SESSION_FILE


class SessionCheck:

    def run(self):

        if not sync_playwright:
            log.error("playwright is not installed — cannot check session")
            return

        if not SESSION_FILE.exists():
            log.error(f"Session file not found: {SESSION_FILE}")
            return

        try:
            with sync_playwright() as p:

                browser = p.chromium.launch(
                    headless=settings.HEADLESS
                )

                context = browser.new_context(
                    storage_state=str(SESSION_FILE)
                )

                page = context.new_page()

                page.goto(
                    "https://linkedin.com/feed"
                )

                page.wait_for_timeout(
                    5000
                )

                log.info(
                    "Session loaded successfully"
                )

                browser.close()

        except Exception as exc:
            log.error(f"Session check failed: {exc}")


if __name__ == "__main__":
    SessionCheck().run()
