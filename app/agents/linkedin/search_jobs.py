"""LinkedIn job search using Playwright with URL-based search and robust JS extraction."""

from pathlib import Path
from typing import List, Dict, Any
from urllib.parse import quote

from app.config.settings import settings
from app.utils.logger import log
from app.utils.paths import LINKEDIN_SESSION_FILE

try:
	from playwright.sync_api import sync_playwright
except Exception:
	sync_playwright = None

SESSION_FILE = str(LINKEDIN_SESSION_FILE)

def _ensure_screenshot_dir() -> Path:
	Path("screenshots/linkedin").mkdir(parents=True, exist_ok=True)
	return Path("screenshots/linkedin")

def search_jobs(
	keywords: List[str] = None,
	locations: List[str] = None,
	max_pages: int = 2,
	max_total: int = 25
) -> List[Dict[str, Any]]:
	"""Search LinkedIn Easy Apply jobs via URL params and scrape results.

	Args:
		max_total: Stop collecting once this many unique jobs are found.
	"""

	if not sync_playwright:
		log.error("playwright is not installed — cannot search jobs")
		return []

	keywords = keywords or settings.TARGET_ROLES
	locations = locations or settings.TARGET_LOCATION

	if not keywords:
		log.warning("No keywords provided for LinkedIn job search")
		return []

	jobs: List[Dict[str, Any]] = []
	screenshot_dir = _ensure_screenshot_dir()

	try:
		with sync_playwright() as p:
			browser = p.chromium.launch(
				headless=settings.HEADLESS,
				args=["--disable-blink-features=AutomationControlled"]
			)

			ctx_kwargs = {
				"viewport": {"width": 1280, "height": 720},
				"user_agent": (
					"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
					"AppleWebKit/537.36 (KHTML, like Gecko) "
					"Chrome/120.0.0.0 Safari/537.36"
				),
			}

			if Path(SESSION_FILE).exists():
				ctx_kwargs["storage_state"] = SESSION_FILE
				log.info("Loaded LinkedIn session from file")

			context = browser.new_context(**ctx_kwargs)
			page = context.new_page()

			for keyword in keywords:
				if len(jobs) >= max_total:
					log.info(f"Reached max_total ({max_total}) — stopping search")
					break

				for location in (locations or [""]):
					if len(jobs) >= max_total:
						break

					try:
						log.info(f"[LinkedIn] Searching: {keyword} in {location or 'Any'}")

						q = quote(keyword)
						loc = quote(location) if location else ""
						search_url = f"https://www.linkedin.com/jobs/search/?keywords={q}&f_AL=true"
						if loc:
							search_url += f"&location={loc}"

						page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
						page.wait_for_timeout(8000)

						for page_num in range(max_pages):
							page.wait_for_timeout(4000)

							page_jobs = page.evaluate("""
								() => {
									const cards = document.querySelectorAll('[data-job-id]');
									const results = [];
									for (const card of cards) {
										let titleEl = card.querySelector('a strong');
										if (!titleEl) titleEl = card.querySelector('h3 a');
										if (!titleEl) titleEl = card.querySelector('a span');
										if (!titleEl) titleEl = card.querySelector('a');

										let companyEl = card.querySelector('[class*="company"]');
										if (!companyEl) companyEl = card.querySelector('[class*="subtitle"]');
										if (!companyEl) {
											const spans = card.querySelectorAll('span');
											for (const s of spans) {
												if (s.innerText && s.innerText.length > 2 && s.innerText.length < 50) {
													companyEl = s;
													break;
												}
											}
										}

										let locEl = card.querySelector('[class*="location"]');
										if (!locEl) locEl = card.querySelector('[class*="metadata"]');

										const linkEl = card.querySelector('a');

										results.push({
											title: titleEl ? titleEl.innerText.trim() : '',
											company: companyEl ? companyEl.innerText.trim() : '',
											location: locEl ? locEl.innerText.trim() : '',
											url: linkEl ? linkEl.href : '',
										});
									}
									return results;
								}
							""")
							log.info(f"[LinkedIn] Found {len(page_jobs)} job cards on page {page_num + 1}")

							if not page_jobs:
								ss_path = screenshot_dir / f"no_jobs_{quote(keyword)}_{quote(location)}_p{page_num}.png"
								page.screenshot(path=str(ss_path))
								break

							for pj in page_jobs:
								if pj.get("title") and pj.get("url"):
									jobs.append({
										"title": pj["title"],
										"company": pj["company"],
										"location": pj["location"],
										"url": pj["url"],
										"source": "linkedin",
										"keyword": keyword,
									})
							if len(jobs) >= max_total:
								break

							page.evaluate("window.scrollBy(0, document.body.scrollHeight)")
							page.wait_for_timeout(3000)

					except Exception as exc:
						log.error(f"[LinkedIn] Search error for '{keyword}' in '{location}': {exc}")

			browser.close()
	except Exception as exc:
		log.error(f"[LinkedIn] Search failed: {exc}")

	# Deduplicate by URL
	seen_urls = set()
	unique_jobs = []
	for job in jobs:
		url = job.get("url", "")
		if url and url not in seen_urls:
			seen_urls.add(url)
			unique_jobs.append(job)

	log.info(f"[LinkedIn] Total unique jobs: {len(unique_jobs)}")
	return unique_jobs[:max_total]