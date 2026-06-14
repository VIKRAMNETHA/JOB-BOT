"""Apply service to track submitted applications."""

from typing import List, Dict, Any
from sqlalchemy.orm import Session
from app.database.repositories import ApplicationRepository
from app.utils.logger import log

def record_application(db: Session, job: Dict[str, Any]) -> bool:
	"""Record a submitted application in the database."""
	try:
		ApplicationRepository.create(db, {
			"job_id": job.get("id", 0),
			"job_title": job.get("title", ""),
			"company": job.get("company", ""),
			"status": "submitted",
			"notes": job.get("source", "")
		})
		return True
	except Exception as exc:
		log.error(f"Failed to record application: {exc}")
		return False

def get_applications(db: Session, limit: int = 100) -> List[Dict[str, Any]]:
	"""Retrieve all recorded applications."""
	apps = ApplicationRepository.get_all(db, limit=limit)
	return [{c.name: getattr(a, c.name) for c in a.__table__.columns} for a in apps]