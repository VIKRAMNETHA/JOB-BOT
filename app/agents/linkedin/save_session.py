"""LinkedIn session state persistence."""

from pathlib import Path

from app.config.settings import settings
from app.utils.logger import log
from app.utils.paths import LINKEDIN_SESSION_FILE

try:
	from playwright.sync_api import sync_playwright
except Exception:
	sync_playwright = None

SESSION_FILE = str(LINKEDIN_SESSION_FILE)

def save_session() -> bool:
	"""Log in and save browser storage state to a JSON file."""

	if not sync_playwright:
		log.error("playwright is not installed — cannot save session")
		return False

	if not settings.LINKEDIN_EMAIL or not settings.LINKEDIN_PASSWORD:
		log.error("LinkedIn credentials are not set in environment")
		return False

	try:
		with sync_playwright() as p:
			browser = p.chromium.launch(headless=settings.HEADLESS)
			context = browser.new_context()
			page = context.new_page()

			log.info("Opening LinkedIn to save session...")
			page.goto("https://www.linkedin.com/login")
			page.fill("#username", settings.LINKEDIN_EMAIL)
			page.fill("#password", settings.LINKEDIN_PASSWORD)
			page.click('button[type="submit"]')
			page.wait_for_timeout(10000)

			Path("storage").mkdir(exist_ok=True)
			context.storage_state(path=SESSION_FILE)
			log.info(f"LinkedIn session saved to {SESSION_FILE}")

			browser.close()
			return True
	except Exception as exc:
		log.error(f"Failed to save LinkedIn session: {exc}")
		return False