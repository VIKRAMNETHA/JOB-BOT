"""Naukri Quick Apply / Direct Apply — Phase 1."""

from pathlib import Path
from typing import List, Dict, Any
from urllib.parse import quote

from app.config.settings import settings
from app.utils.logger import log
from app.services.application_tracker import record_application, is_already_applied
from app.utils.paths import NAUKRI_SESSION_FILE

try:
	from playwright.sync_api import sync_playwright
except Exception:
	sync_playwright = None

SESSION_FILE = str(NAUKRI_SESSION_FILE)

def _ensure_dirs():
	Path("screenshots/applications").mkdir(parents=True, exist_ok=True)
	Path("debug/html").mkdir(parents=True, exist_ok=True)

def _save_debug(page, job_title: str, step: str):
	"""Save screenshot and HTML for debugging."""
	try:
		tsafe = quote(job_title.replace(" ", "_"))[:30] if job_title else "unknown"
		ss_path = f"screenshots/applications/naukri_{tsafe}_{step}.png"
		page.screenshot(path=ss_path)
		log.info(f"Screenshot saved → {ss_path}")
	except Exception:
		pass
	try:
		html_path = f"debug/html/naukri_{tsafe}_{step}.html"
		Path(html_path).write_text(page.content(), encoding="utf-8")
	except Exception:
		pass

def _upload_resume(page, resume_path: str) -> bool:
	"""Upload resume if file input is present."""
	if not Path(resume_path).exists():
		return False
	try:
		inp = page.locator('input[type="file"]')
		if inp.count():
			inp.set_input_files(resume_path)
			log.info(f"Resume uploaded: {resume_path}")
			page.wait_for_timeout(2000)
			return True
	except Exception as exc:
		log.error(f"Resume upload failed: {exc}")
	return False

def _fill_common_fields(page) -> List[str]:
	"""Fill common Naukri application fields from .env."""
	filled = []
	# Notice period
	if settings.NOTICE_PERIOD:
		try:
			labels = page.locator("label").all()
			for lbl in labels:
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
	# Experience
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
							filled.append("total_experience")
							break
		except Exception:
			pass
	# Current CTC
	if settings.CURRENT_CTC:
		try:
			labels = page.locator("label").all()
			for lbl in labels:
				text = lbl.inner_text().lower()
				if "current ctc" in text or "current salary" in text:
					for_attr = lbl.get_attribute("for")
					if for_attr:
						inp = page.locator(f"#{for_attr}")
						if inp.count():
							inp.fill(settings.CURRENT_CTC)
							filled.append("current_ctc")
							break
		except Exception:
			pass
	# Expected CTC
	if settings.EXPECTED_CTC:
		try:
			labels = page.locator("label").all()
			for lbl in labels:
				text = lbl.inner_text().lower()
				if "expected ctc" in text or "expected salary" in text:
					for_attr = lbl.get_attribute("for")
					if for_attr:
						inp = page.locator(f"#{for_attr}")
						if inp.count():
							inp.fill(settings.EXPECTED_CTC)
							filled.append("expected_ctc")
							break
		except Exception:
			pass
	return filled

def _detect_success(page) -> bool:
	"""Detect if an application was actually submitted.

	Requires positive confirmation — either an explicit success message or an
	"Applied" status on the button. The mere absence of an "Apply" button is NOT
	treated as success, because it also happens on errors, slow loads, modals,
	and blocked pages (which previously caused false-positive records).
	"""
	try:
		for text in ["successfully applied", "application sent", "applied successfully",
		             "you have applied", "applied to this job"]:
			if page.locator(f"text={text}").count():
				return True
		# A button/label that now reads "Applied" is a reliable positive signal.
		for sel in ["button:has-text('Applied')", "span:has-text('Applied')",
		            "[class*='applied']"]:
			if page.locator(sel).count():
				return True
	except Exception:
		pass
	return False

def _detect_errors(page) -> List[str]:
	"""Detect validation errors."""
	errors = []
	try:
		els = page.locator("[class*='error'], [class*='alert'], [aria-invalid='true']").all()
		for el in els:
			try:
				text = el.inner_text().strip()
				if text and len(text) < 200:
					errors.append(text)
			except Exception:
				pass
	except Exception:
		pass
	return errors

def apply_jobs(
	jobs: List[Dict[str, Any]],
	max_applications: int = 10
) -> List[Dict[str, Any]]:
	"""Apply to Naukri jobs with production-ready handling."""

	if not sync_playwright:
		log.error("playwright is not installed — cannot apply jobs")
		return []

	_ensure_dirs()
	applied: List[Dict[str, Any]] = []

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
				log.info("Loaded Naukri session for applying")

			context = browser.new_context(**ctx_kwargs)
			page = context.new_page()

			for job in jobs[:max_applications]:
				title = job.get("title", "Unknown")
				company = job.get("company", "Unknown")
				url = job.get("url", "")
				if not url:
					log.warning(f"Skipping job with no URL: {title}")
					record_application(job, "SKIPPED", "No URL provided")
					continue

				if not url.startswith("http"):
					url = "https://www.naukri.com" + url

				# Skip if already applied
				if is_already_applied(url):
					log.info(f"Already applied to {title} @ {company} — skipping")
					record_application(job, "SKIPPED", "Already applied")
					continue

				log.info("=" * 60)
				log.info(f"[JOB FOUND] {title} @ {company}")
				log.info(f"[JOB QUEUED] {url}")
				log.info("=" * 60)

				try:
					page.goto(url, wait_until="domcontentloaded", timeout=30000)
					page.wait_for_timeout(5000)
					current_url = page.url
					log.info(f"Current URL: {current_url}")
					_save_debug(page, title, "01_opened_job")

					# Find Apply button
					apply_btn = page.locator("button:has-text('Apply')")
					if not apply_btn.count():
						apply_btn = page.locator("a:has-text('Apply')")
					if not apply_btn.count():
						apply_btn = page.locator("button[class*='apply']")
					if not apply_btn.count():
						log.info("No Apply button found — SKIPPING")
						record_application(job, "SKIPPED", "No Apply button")
						_save_debug(page, title, "02_no_apply_btn")
						continue

					log.info("Apply button found — clicking")
					apply_btn.first.click()
					page.wait_for_timeout(3000)
					log.info("Apply button clicked")
					_save_debug(page, title, "03_after_click")

					# Handle potential multi-step form
					max_steps = 5
					step_result = "FAILED"
					step_error = ""

					for step in range(max_steps):
						page.wait_for_timeout(2000)

						# Upload resume if asked
						if _upload_resume(page, settings.RESUME_PATH):
							_save_debug(page, title, f"04_resume_step{step}")

						# Fill common fields
						filled = _fill_common_fields(page)
						if filled:
							log.info(f"Auto-filled fields: {filled}")

						# Optional: deterministic resolver (non-invasive, toggleable)
						try:
							from app.config.settings import settings as _settings
							if getattr(_settings, "USE_DETERMINISTIC_RESOLVER", False):
								try:
									from app.services.question_resolver import QuestionResolver
									resolver = QuestionResolver(page)
									stats = resolver.fill_form()
									log.info(f"[RESOLVER] Naukri fill stats: {stats}")
									if stats.get("unresolved", 0) > 0:
										log.warning(f"[RESOLVER] Unresolved questions remain: {stats['unresolved']}")
								except Exception as exc:
									log.debug(f"[RESOLVER] Naukri resolver failed: {exc}")
						except Exception:
							pass

						# Check for errors
						errors = _detect_errors(page)
						if errors:
							log.warning(f"Validation errors: {errors}")

						# Check for success
						if _detect_success(page):
							log.info(f"SUCCESS: Application submitted for {title}")
							step_result = "SUCCESS"
							applied.append(job)
							_save_debug(page, title, "05_success")
							break

						# Try clicking any Continue/Next/Submit button
						clicked = False
						for btn_text in ["Submit", "Continue", "Next", "Save", "Apply"]:
							btn = page.locator(f"button:has-text('{btn_text}')")
							if btn.count() and btn.is_visible():
								btn.first.click()
								log.info(f"Clicked '{btn_text}' button")
								clicked = True
								break
						if not clicked:
							break

						page.wait_for_timeout(2000)

					# If not success after all steps, check one more time
					if step_result != "SUCCESS":
						if _detect_success(page):
							step_result = "SUCCESS"
							applied.append(job)
						else:
							step_result = "REQUIRES_MANUAL_ACTION"
							step_error = "Could not confirm application success"

					_save_debug(page, title, "06_final")
					record_application(
						job,
						status=step_result,
						error=step_error,
					)
					log.info(f"Result: {step_result} for {title}")

				except Exception as exc:
					log.error(f"Exception applying to {title}: {exc}")
					_save_debug(page, title, "99_error")
					record_application(job, "FAILED", str(exc))

			browser.close()
	except Exception as exc:
		log.error(f"Naukri apply failed: {exc}")

	log.info(f"Total Naukri applications submitted: {len(applied)}")
	return applied