"""Job service orchestrating search and persistence."""

from typing import List, Dict, Any
from sqlalchemy.orm import Session
from app.database.repositories import JobRepository
from app.database.schema import JobCreate
from app.utils.logger import log

def store_jobs(db: Session, jobs: List[Dict[str, Any]]) -> int:
	"""Store scraped jobs in the database, skipping duplicates by URL."""
	stored = 0
	existing_urls = {j.url for j in JobRepository.get_all(db, limit=10000)}
	for job_dict in jobs:
		if job_dict.get("url") in existing_urls:
			continue
		try:
			JobRepository.create(db, job_dict)
			stored += 1
		except Exception as exc:
			log.warning(f"Failed to store job: {exc}")
	log.info(f"Stored {stored} new jobs")
	return stored

def get_jobs(db: Session, status: str = None, limit: int = 100) -> List[Dict[str, Any]]:
	"""Retrieve jobs, optionally filtered by status."""
	jobs = JobRepository.get_all(db, limit=limit)
	if status:
		jobs = [j for j in jobs if j.status == status]
	return [{c.name: getattr(j, c.name) for c in j.__table__.columns} for j in jobs]

def update_job_status(db: Session, job_id: int, status: str) -> bool:
	"""Update the status of a job."""
	job = JobRepository.update(db, job_id, {"status": status})
	return job is not None