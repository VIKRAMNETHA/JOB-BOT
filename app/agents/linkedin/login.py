from pathlib import Path

from app.config.settings import settings
from app.utils.logger import log
from app.utils.paths import LINKEDIN_SESSION_FILE

SESSION_FILE = str(LINKEDIN_SESSION_FILE)

try:
	from playwright.sync_api import sync_playwright
except Exception:
	sync_playwright = None


class LinkedInLogin:

	def login(self):
		if not sync_playwright:
			log.error("playwright is not installed — cannot perform login")
			return False

		if not settings.LINKEDIN_EMAIL or not settings.LINKEDIN_PASSWORD:
			log.error("LinkedIn credentials are not set in environment")
			return False

		Path("screenshots/linkedin").mkdir(parents=True, exist_ok=True)
		page = None

		try:
			with sync_playwright() as p:
				browser = p.chromium.launch(
					headless=settings.HEADLESS,
					args=["--disable-blink-features=AutomationControlled"]
				)

				context = browser.new_context(
					viewport={"width": 1280, "height": 720},
					user_agent=(
						"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
						"AppleWebKit/537.36 (KHTML, like Gecko) "
						"Chrome/120.0.0.0 Safari/537.36"
					),
				)

				page = context.new_page()
				log.info("Opening LinkedIn...")

				page.goto(
					"https://www.linkedin.com/login",
					wait_until="load",
					timeout=60000
				)
				page.wait_for_timeout(6000)
				page.screenshot(path="screenshots/linkedin/01_login_page.png")

				# Fill email using JavaScript eval as fallback
				email_filled = page.evaluate("""
					(email) => {
						const inputs = document.querySelectorAll('input');
						for (const inp of inputs) {
							if (inp.type === 'email' || inp.autocomplete === 'username' || inp.id === 'username') {
								inp.value = email;
								inp.dispatchEvent(new Event('input', { bubbles: true }));
								return inp.id || inp.name || inp.type;
							}
						}
						return null;
					}
				""", settings.LINKEDIN_EMAIL)
				if email_filled:
					log.info(f"Filled email via JS on element: {email_filled}")
				else:
					raise RuntimeError("Could not find email input via JS")

				# Fill password using JavaScript eval as fallback
				pwd_filled = page.evaluate("""
					(pwd) => {
						const inputs = document.querySelectorAll('input');
						for (const inp of inputs) {
							if (inp.type === 'password' || inp.autocomplete === 'current-password') {
								inp.value = pwd;
								inp.dispatchEvent(new Event('input', { bubbles: true }));
								return inp.id || inp.name || inp.type;
							}
						}
						return null;
					}
				""", settings.LINKEDIN_PASSWORD)
				if pwd_filled:
					log.info(f"Filled password via JS on element: {pwd_filled}")
				else:
					raise RuntimeError("Could not find password input via JS")

				page.wait_for_timeout(1000)
				page.screenshot(path="screenshots/linkedin/02_filled_form.png")

				# Click sign in via robust JS button finder
				clicked = page.evaluate("""
					() => {
						// Try exact selector first
						let btn = document.querySelector('button[type=\"submit\"]');
						if (!btn) {
							// Try by aria-label
							btn = document.querySelector('button[aria-label*=\"Sign\"]');
						}
						if (!btn) {
							// Try any button containing "Sign in" text
							const buttons = document.querySelectorAll('button');
							for (const b of buttons) {
								if (b.innerText.includes('Sign in') || b.innerText.includes('Signin')) {
									btn = b;
									break;
								}
							}
						}
						if (btn) {
							// Simulate full pointer event sequence
							btn.focus();
							btn.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
							btn.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));
							btn.click();
							return 'clicked: ' + btn.innerText.trim().slice(0, 30);
						}
						return 'not-found';
					}
				""")
				log.info(f"Sign in button result: {clicked}")

				# Wait for navigation to feed (success) or stay on login (failure)
				page.wait_for_timeout(12000)
				url = page.url
				log.info(f"Current URL after login: {url}")
				page.screenshot(path="screenshots/linkedin/03_after_submit.png")

				if "/feed" not in url and "/checkpoint" not in url and "/jobs" not in url:
					raise RuntimeError(f"Login may have failed — current URL: {url}")

				Path("storage").mkdir(exist_ok=True)
				context.storage_state(path=SESSION_FILE)
				log.info(f"Session saved → {SESSION_FILE}")

				browser.close()
				return True

		except Exception as exc:
			log.error(f"Login failed: {exc}")
			try:
				if page:
					page.screenshot(path="screenshots/linkedin/99_error.png")
					log.info("Screenshot saved → screenshots/linkedin/99_error.png")
			except Exception:
				pass
			return False


if __name__ == "__main__":
	LinkedInLogin().login()