"""Naukri session state persistence."""

from pathlib import Path

from app.config.settings import settings
from app.utils.logger import log
from app.utils.paths import NAUKRI_SESSION_FILE

try:
	from playwright.sync_api import sync_playwright
except Exception:
	sync_playwright = None

SESSION_FILE = str(NAUKRI_SESSION_FILE)

def save_session() -> bool:
	"""Log in to Naukri and save browser storage state."""

	if not sync_playwright:
		log.error("playwright is not installed — cannot save session")
		return False

	if not settings.NAUKRI_EMAIL or not settings.NAUKRI_PASSWORD:
		log.error("Naukri credentials are not set in environment")
		return False

	try:
		with sync_playwright() as p:
			browser = p.chromium.launch(headless=settings.HEADLESS)
			context = browser.new_context()
			page = context.new_page()

			log.info("Opening Naukri to save session...")
			page.goto("https://www.naukri.com/nlogin/login")
			page.wait_for_timeout(3000)
			page.fill("input[placeholder*='Enter Email ID']", settings.NAUKRI_EMAIL)
			page.fill("input[placeholder*='Enter Password']", settings.NAUKRI_PASSWORD)
			page.click("button[type='submit']")
			page.wait_for_timeout(10000)

			Path("storage").mkdir(exist_ok=True)
			context.storage_state(path=SESSION_FILE)
			log.info(f"Naukri session saved to {SESSION_FILE}")

			browser.close()
			return True
	except Exception as exc:
		log.error(f"Failed to save Naukri session: {exc}")
		return False