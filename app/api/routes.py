"""API routes for Job Agent AI."""

from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.database.schema import JobResponse, ApplicationResponse
from app.database.repositories import JobRepository, ApplicationRepository
from app.services.job_service import get_jobs, update_job_status
from app.services.apply_service import get_applications
from app.services.application_tracker import get_dashboard_stats
from app.agents.linkedin.login import LinkedInLogin
from app.agents.naukri.login import login as naukri_login
from app.scheduler.task_runner import run_search_pipeline
from app.config.settings import settings
from app.utils.logger import log

router = APIRouter()

# In-memory status of the most recent /run invocation so callers can poll
# whether a background pipeline succeeded or failed.
_run_status: dict = {"state": "idle", "result": None, "error": None}

DASHBOARD_HTML = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")

@router.get("/health", tags=["health"])
def health_check():
	return {"status": "ok", "agent": "job-agent-ai"}

@router.get("/jobs", response_model=List[JobResponse], tags=["jobs"])
def list_jobs(status: str = None, limit: int = 100, db: Session = Depends(get_db)):
	return get_jobs(db, status=status, limit=limit)

@router.get("/jobs/{job_id}", response_model=JobResponse, tags=["jobs"])
def get_job(job_id: int, db: Session = Depends(get_db)):
	job = JobRepository.get_by_id(db, job_id)
	if not job:
		raise HTTPException(status_code=404, detail="Job not found")
	return job

@router.patch("/jobs/{job_id}/status", tags=["jobs"])
def patch_job_status(job_id: int, status: str, db: Session = Depends(get_db)):
	updated = update_job_status(db, job_id, status)
	if not updated:
		raise HTTPException(status_code=404, detail="Job not found")
	return {"message": "Status updated", "job_id": job_id, "status": status}

@router.get("/applications", response_model=List[ApplicationResponse], tags=["applications"])
def list_applications(limit: int = 100, db: Session = Depends(get_db)):
	return get_applications(db, limit=limit)

@router.post("/agents/linkedin/login", tags=["agents"])
def linkedin_login_endpoint():
	LinkedInLogin().login()
	return {"message": "LinkedIn login executed"}

@router.post("/agents/naukri/login", tags=["agents"])
def naukri_login_endpoint():
	naukri_login()
	return {"message": "Naukri login executed"}

@router.post("/agents/search", tags=["agents"])
def trigger_search(db: Session = Depends(get_db)):
	profile = {
		"target_roles": settings.TARGET_ROLES,
		"target_locations": settings.TARGET_LOCATION,
		"experience": settings.EXPERIENCE,
	}
	matched = run_search_pipeline(profile)
	return {"message": "Search completed", "matched_jobs": len(matched)}

@router.get("/stats", tags=["dashboard"])
def dashboard_stats():
	"""Return application statistics for the dashboard."""
	return get_dashboard_stats()

@router.get("/dashboard", response_class=HTMLResponse, tags=["dashboard"])
def dashboard_page():
	"""Serve the analytics dashboard HTML page."""
	return DASHBOARD_HTML

@router.post("/run", tags=["agents"])
def run_agent_endpoint(resume: str = "resumes/VIKRAM_GUNTUKA_RESUME.pdf", max_applications: int = 5):
	"""Trigger the job application pipeline."""
	from app.agents.apply_engine import run_agent
	import threading

	def _run():
		_run_status.update(state="running", result=None, error=None)
		try:
			result = run_agent(resume_path=resume, max_applications=max_applications)
			_run_status.update(state="completed", result=result, error=None)
		except Exception as exc:
			log.error(f"Agent run failed: {exc}")
			_run_status.update(state="failed", error=str(exc))

	# Run in background thread so API responds immediately
	threading.Thread(target=_run, daemon=True).start()
	return {"message": "Job agent started", "resume": resume, "max_applications": max_applications}

@router.get("/run/status", tags=["agents"])
def run_status():
	"""Return the status of the most recent /run invocation."""
	return _run_status