from app.config.settings import settings

try:
	from playwright.sync_api import sync_playwright

	class BrowserManager:

		def __init__(self):

			self.p=None
			self.browser=None
			self.page=None


		def start(self):

			self.p=sync_playwright().start()

			self.browser=(
				self.p.chromium.launch(
					headless=settings.HEADLESS
				)
			)

			self.page=(
				self.browser.new_page()
			)

			return self.page


		def close(self):

			if self.browser:

				self.browser.close()

			if self.p:

				self.p.stop()

except Exception:
	# Playwright not installed — provide a stubbed BrowserManager so imports don't fail
	class BrowserManager:
		def __init__(self):
			self.p = None
			self.browser = None
			self.page = None

		def start(self):
			raise RuntimeError("playwright is not installed in this environment")

		def close(self):
			return