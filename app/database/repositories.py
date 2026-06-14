"""Database repository functions for CRUD operations."""

from typing import List, Optional
from sqlalchemy.orm import Session
from app.database.models import Job, Application

class JobRepository:
	@staticmethod
	def create(db: Session, job_data: dict) -> Job:
		job = Job(**job_data)
		db.add(job)
		db.commit()
		db.refresh(job)
		return job

	@staticmethod
	def get_all(db: Session, skip: int = 0, limit: int = 100) -> List[Job]:
		return db.query(Job).offset(skip).limit(limit).all()

	@staticmethod
	def get_by_id(db: Session, job_id: int) -> Optional[Job]:
		return db.query(Job).filter(Job.id == job_id).first()

	@staticmethod
	def update(db: Session, job_id: int, updates: dict) -> Optional[Job]:
		job = db.query(Job).filter(Job.id == job_id).first()
		if job:
			for key, value in updates.items():
				setattr(job, key, value)
			db.commit()
			db.refresh(job)
		return job

	@staticmethod
	def delete(db: Session, job_id: int) -> bool:
		job = db.query(Job).filter(Job.id == job_id).first()
		if job:
			db.delete(job)
			db.commit()
			return True
		return False

class ApplicationRepository:
	@staticmethod
	def create(db: Session, app_data: dict) -> Application:
		application = Application(**app_data)
		db.add(application)
		db.commit()
		db.refresh(application)
		return application

	@staticmethod
	def get_all(db: Session, skip: int = 0, limit: int = 100) -> List[Application]:
		return db.query(Application).offset(skip).limit(limit).all()

	@staticmethod
	def get_by_id(db: Session, app_id: int) -> Optional[Application]:
		return db.query(Application).filter(Application.id == app_id).first()

	@staticmethod
	def update(db: Session, app_id: int, updates: dict) -> Optional[Application]:
		application = db.query(Application).filter(Application.id == app_id).first()
		if application:
			for key, value in updates.items():
				setattr(application, key, value)
			db.commit()
			db.refresh(application)
		return application