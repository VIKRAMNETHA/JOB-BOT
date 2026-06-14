"""LinkedIn Easy Apply — Phase 1."""

from pathlib import Path
from typing import List, Dict, Any
from urllib.parse import quote

from app.config.settings import settings
from app.utils.logger import log
from app.services.application_tracker import record_application, is_already_applied
from app.utils.paths import LINKEDIN_SESSION_FILE

try:
	from playwright.sync_api import sync_playwright
except Exception:
	sync_playwright = None

SESSION_FILE = str(LINKEDIN_SESSION_FILE)
RESUME = settings.RESUME_PATH

def _ensure_dirs():
	Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
	Path("debug/html").mkdir(parents=True, exist_ok=True)

def _save_debug(page, job_title: str, step: str):
	try:
		tsafe = quote(job_title.replace(" ", "_"))[:30] if job_title else "unknown"
		ss_path = f"screenshots/applications/linkedin_{tsafe}_{step}.png"
		page.screenshot(path=ss_path)
		log.info(f"[SCREENSHOT] {ss_path}")
	except Exception:
		pass

def _has_easy_apply(page) -> bool:
	return page.evaluate("""
		() => {
			const btns = document.querySelectorAll('button');
			for (const b of btns) {
				const text = b.innerText.trim() || '';
				const aria = b.getAttribute('aria-label') || '';
				if (text.includes('Easy Apply') || aria.includes('Easy Apply')) return true;
			}
			return false;
		}
	""")

def _click_easy_apply(page) -> bool:
	result = page.evaluate("""
		() => {
			const btns = document.querySelectorAll('button');
			for (const b of btns) {
				const text = b.innerText.trim() || '';
				const aria = b.getAttribute('aria-label') || '';
				if (text.includes('Easy Apply') || aria.includes('Easy Apply')) {
					b.click();
					return 'clicked';
				}
			}
			return 'not-found';
		}
	""")
	return result == 'clicked'

def _click_modal_button(page) -> str:
	result = page.evaluate("""
		() => {
			const modal = document.querySelector('[role="dialog"], .artdeco-modal, .jobs-easy-apply-modal');
			if (!modal) return 'no-modal';
			const btns = modal.querySelectorAll('button');
			for (const b of btns) {
				const aria = b.getAttribute('aria-label') || '';
				const text = b.innerText.trim() || '';
				if (aria.includes('Submit application') || text.includes('Submit application')) {
					b.click(); return 'submit';
				}
				if (aria.includes('Review your application') || text.includes('Review')) {
					b.click(); return 'review';
				}
				if (aria.includes('Continue to next step') || text.includes('Next') || text.includes('Continue')) {
					b.click(); return 'next';
				}
			}
			return '';
		}
	""")
	return result if result not in ('no-modal', '') else ''

def _is_success(page) -> bool:
	for text in ["Application sent", "Your application has been submitted", "successfully applied"]:
		if page.locator(f"text={text}").count():
			return True
	if page.locator("button[aria-label='Dismiss']").count():
		return True
	return False

def _upload_resume(page) -> bool:
	if not Path(RESUME).exists():
		log.warning(f"Resume not found: {RESUME}")
		return False
	try:
		inp = page.locator('input[type="file"]')
		if inp.count():
			inp.set_input_files(RESUME)
			page.wait_for_timeout(2000)
			log.info("[RESUME UPLOADED]")
			return True
	except Exception as exc:
		log.warning(f"Resume upload error: {exc}")
	return False

def _fill_common_fields(page):
	answered = []
	try:
		phone = page.locator('input[id*="phone"], input[name*="phone"], input[placeholder*="phone" i]')
		if phone.count() and phone.is_visible():
			phone.fill("+919999999999")
			answered.append("phone")
	except Exception:
		pass
	if settings.TOTAL_EXPERIENCE:
		try:
			labels = page.locator("label").all()
			for lbl in labels:
				if "experience" in lbl.inner_text().lower():
					for_attr = lbl.get_attribute("for")
					if for_attr:
						inp = page.locator(f"#{for_attr}")
						if inp.count():
							inp.fill(settings.TOTAL_EXPERIENCE)
							answered.append("experience")
							break
		except Exception:
			pass
	if answered:
		log.info(f"[FIELDS FILLED] {answered}")

def apply_jobs(
	jobs: List[Dict[str, Any]],
	max_applications: int = 10
) -> List[Dict[str, Any]]:
	"""Apply to LinkedIn Easy Apply jobs only.

	Opens job URL directly, detects Easy Apply button,
	and navigates the multi-step application modal.
	"""

	if not sync_playwright:
		log.error("playwright is not installed — cannot apply jobs")
		return []

	_ensure_dirs()
	applied: List[Dict[str, Any]] = []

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
				log.info("Loaded LinkedIn session for applying")

			context = browser.new_context(**ctx_kwargs)
			page = context.new_page()

			for job in jobs[:max_applications]:
				title = job.get("title", "Unknown")
				company = job.get("company", "Unknown")
				url = job.get("url", "")
				if not url:
					log.info(f"[SKIP] No URL for {title}")
					record_application(job, "SKIPPED", "No URL")
					continue

				# Skip if already applied
				if is_already_applied(url):
					log.info(f"[SKIP] Already applied: {title}")
					record_application(job, "SKIPPED", "Already applied")
					continue

				log.info("=" * 60)
				log.info(f"[JOB FOUND] {title} @ {company}")
				log.info(f"[JOB QUEUED] {url}")
				log.info("=" * 60)

				try:
					# STEP 1: Open job page
					log.info("[STEP 1] Opening job page...")
					if not url.startswith("http"):
						url = "https://www.linkedin.com" + url
					page.goto(url, wait_until="domcontentloaded", timeout=30000)
					page.wait_for_timeout(5000)
					log.info(f"[STEP 1] Page loaded: {page.url}")
					_save_debug(page, title, "01_before_apply")

					# STEP 2: Detect Easy Apply
					log.info("[STEP 2] Detecting Easy Apply button...")
					if not _has_easy_apply(page):
						log.info("[SKIP] No Easy Apply button")
						record_application(job, "SKIPPED", "No Easy Apply button")
						_save_debug(page, title, "02_no_easy_apply")
						continue
					log.info("[EASY APPLY FOUND]")

					# STEP 3: Click Easy Apply
					log.info("[STEP 3] Clicking Easy Apply...")
					if not _click_easy_apply(page):
						log.error("[FAIL] Could not click Easy Apply")
						record_application(job, "FAILED", "Easy Apply click failed")
						continue
					page.wait_for_timeout(4000)
					log.info("[APPLY CLICKED]")
					_save_debug(page, title, "03_after_apply_click")

					# STEP 4: Resume upload
					log.info("[STEP 4] Checking resume upload...")
					_upload_resume(page)
					_save_debug(page, title, "04_after_resume")

					# STEP 5: Fill required fields
					log.info("[STEP 5] Filling required fields...")
					_fill_common_fields(page)

					# Optional: deterministic resolver (non-invasive, toggleable)
					try:
						from app.config.settings import settings as _settings
						if getattr(_settings, "USE_DETERMINISTIC_RESOLVER", False):
							try:
								from app.services.question_resolver import QuestionResolver
								resolver = QuestionResolver(page)
								stats = resolver.fill_form()
								log.info(f"[RESOLVER] LinkedIn fill stats: {stats}")
								# Do not change submission flow; just log unresolved count
								if stats.get("unresolved", 0) > 0:
									log.warning(f"[RESOLVER] Unresolved questions remain: {stats['unresolved']}")
							except Exception as exc:
								log.debug(f"[RESOLVER] LinkedIn resolver failed: {exc}")
					except Exception:
						pass

					# STEP 6: Multi-step navigation
					log.info("[STEP 6] Navigating application form...")
					step_result = "FAILED"
					step_error = ""
					for step in range(8):
						page.wait_for_timeout(2000)
						btn = _click_modal_button(page)
						if btn == "submit":
							page.wait_for_timeout(3000)
							_save_debug(page, title, "05_before_submit")
							if _is_success(page):
								log.info("[APPLICATION SUBMITTED]")
								step_result = "SUCCESS"
								applied.append(job)
							else:
								step_result = "FAILED"
								step_error = "No success confirmation"
							_save_debug(page, title, "06_after_submit")
							break
						elif btn == "":
							if _is_success(page):
								log.info("[APPLICATION SUBMITTED]")
								step_result = "SUCCESS"
								applied.append(job)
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

					record_application(job, status=step_result, error=step_error)
					log.info(f"[RESULT] {step_result} for {title}")

				except Exception as exc:
					log.error(f"[FAIL] Exception: {exc}")
					_save_debug(page, title, "99_error")
					record_application(job, "FAILED", str(exc))

			browser.close()

	log.info(f"[SUMMARY] LinkedIn applications submitted: {len(applied)}")
	return applied