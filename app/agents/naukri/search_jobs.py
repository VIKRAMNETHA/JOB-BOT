"""Naukri job search using Playwright with URL-based search and robust JS extraction."""

from pathlib import Path
from typing import List, Dict, Any
from urllib.parse import quote

from app.config.settings import settings
from app.utils.logger import log
from app.utils.paths import NAUKRI_SESSION_FILE

try:
	from playwright.sync_api import sync_playwright
except Exception:
	sync_playwright = None

SESSION_FILE = str(NAUKRI_SESSION_FILE)

def _ensure_screenshot_dir() -> Path:
	Path("screenshots/naukri").mkdir(parents=True, exist_ok=True)
	return Path("screenshots/naukri")

def search_jobs(
	keywords: List[str] = None,
	locations: List[str] = None,
	max_pages: int = 2,
	max_total: int = 25
) -> List[Dict[str, Any]]:
	"""Search Naukri jobs and return a list of job dictionaries.

	Args:
		max_total: Stop collecting once this many unique jobs are found.
	"""

	if not sync_playwright:
		log.error("playwright is not installed — cannot search jobs")
		return []

	keywords = keywords or settings.TARGET_ROLES
	locations = locations or settings.TARGET_LOCATION

	if not keywords:
		log.warning("No keywords provided for Naukri job search")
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
				log.info("Loaded Naukri session from file")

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
						log.info(f"[Naukri] Searching: {keyword} in {location or 'Any'}")

						q = keyword.replace(' ', '-').lower()
						loc = location.replace(' ', '-').lower() if location else ""
						search_url = f"https://www.naukri.com/{q}-jobs"
						if loc:
							search_url += f"-in-{loc}"

						page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
						page.wait_for_timeout(8000)

						for page_num in range(max_pages):
							page.wait_for_timeout(4000)

							page_jobs = page.evaluate("""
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
										if (!companyEl) companyEl = card.querySelector('a[href*="/jobs-in-"]');

										let expEl = card.querySelector('.exp');
										if (!expEl) expEl = card.querySelector('[class*="experience"]');

										let locEl = card.querySelector('.loc');
										if (!locEl) locEl = card.querySelector('[class*="location"]');

										results.push({
											title: titleEl ? titleEl.innerText.trim() : '',
											company: companyEl ? companyEl.innerText.trim() : '',
											experience: expEl ? expEl.innerText.trim() : '',
											location: locEl ? locEl.innerText.trim() : '',
											url: titleEl ? titleEl.href : '',
										});
									}
									return results;
								}
							""")
							log.info(f"[Naukri] Found {len(page_jobs)} job cards on page {page_num + 1}")

							if not page_jobs:
								ss_path = screenshot_dir / f"no_jobs_{quote(keyword)}_{quote(location)}_p{page_num}.png"
								page.screenshot(path=str(ss_path))
								break

							for pj in page_jobs:
								if pj.get("title") and pj.get("url"):
									jobs.append({
										"title": pj["title"],
										"company": pj["company"],
										"experience": pj.get("experience", ""),
										"location": pj.get("location", ""),
										"url": pj["url"],
										"source": "naukri",
										"keyword": keyword,
									})
							if len(jobs) >= max_total:
								break

							# Click next page
							next_ok = page.evaluate("""
								() => {
									const next = document.querySelector('a[title="Next"], a[rel="next"]');
									if (next) { next.click(); return true; }
									return false;
								}
							""")
							if next_ok:
								page.wait_for_timeout(5000)
							else:
								break

					except Exception as exc:
						log.error(f"[Naukri] Search error for '{keyword}' in '{location}': {exc}")

			browser.close()
	except Exception as exc:
		log.error(f"[Naukri] Search failed: {exc}")

	# Deduplicate by URL
	seen_urls = set()
	unique_jobs = []
	for job in jobs:
		url = job.get("url", "")
		if url and url not in seen_urls:
			seen_urls.add(url)
			unique_jobs.append(job)

	log.info(f"[Naukri] Total unique jobs: {len(unique_jobs)}")
	return unique_jobs[:max_total]