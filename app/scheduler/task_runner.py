"""Task runner to execute job search and apply workflows."""

from typing import List, Dict, Any
from app.utils.logger import log
from app.services.matching_service import filter_matching_jobs
from app.agents.linkedin.search_jobs import search_jobs as linkedin_search
from app.agents.linkedin.apply_jobs import apply_jobs as linkedin_apply
from app.agents.naukri.search_jobs import search_jobs as naukri_search
from app.agents.naukri.apply_jobs import apply_jobs as naukri_apply

def run_search_pipeline(profile: Dict[str, Any]) -> List[Dict[str, Any]]:
	"""Run search on all sources, store jobs, and return matched jobs."""
	log.info("Starting job search pipeline")
	all_jobs: List[Dict[str, Any]] = []

	try:
		all_jobs.extend(linkedin_search())
	except Exception as exc:
		log.error(f"LinkedIn search error: {exc}")

	try:
		all_jobs.extend(naukri_search())
	except Exception as exc:
		log.error(f"Naukri search error: {exc}")

	# Store in DB
	from app.database.db import SessionLocal
	from app.services.job_service import store_jobs
	db = SessionLocal()
	try:
		store_jobs(db, all_jobs)
	finally:
		db.close()

	# Match and return
	matched = filter_matching_jobs(all_jobs, profile)
	log.info(f"Search pipeline complete: {len(matched)} matched jobs")
	return matched

def run_apply_pipeline(jobs: List[Dict[str, Any]], max_applications: int = 5) -> None:
	"""Apply to matched jobs across platforms and record applications."""
	log.info("Starting apply pipeline")

	linkedin_jobs = [j for j in jobs if j.get("source") == "linkedin"]
	naukri_jobs = [j for j in jobs if j.get("source") == "naukri"]

	applied: List[Dict[str, Any]] = []
	try:
		applied.extend(linkedin_apply(linkedin_jobs, max_applications=max_applications))
	except Exception as exc:
		log.error(f"LinkedIn apply error: {exc}")

	try:
		applied.extend(naukri_apply(naukri_jobs, max_applications=max_applications))
	except Exception as exc:
		log.error(f"Naukri apply error: {exc}")

	# Record in DB
	from app.database.db import SessionLocal
	from app.services.apply_service import record_application
	from app.services.job_service import update_job_status
	db = SessionLocal()
	try:
		for job in applied:
			record_application(db, job)
			if job.get("id"):
				update_job_status(db, job["id"], "applied")
	finally:
		db.close()

	log.info(f"Apply pipeline complete: {len(applied)} applications submitted")