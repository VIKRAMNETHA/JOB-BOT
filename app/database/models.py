"""SQLAlchemy ORM models."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Boolean
from app.database.db import Base

class Job(Base):
	__tablename__ = "jobs"

	id = Column(Integer, primary_key=True, index=True)
	title = Column(String, nullable=False)
	company = Column(String, nullable=False)
	location = Column(String)
	experience = Column(String)
	url = Column(Text)
	source = Column(String, default="unknown")
	keyword = Column(String)
	score = Column(Float, default=0.0)
	status = Column(String, default="new")  # new, applied, rejected, saved
	created_at = Column(DateTime, default=datetime.utcnow)
	updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Application(Base):
	__tablename__ = "applications"

	id = Column(Integer, primary_key=True, index=True)
	job_id = Column(Integer)
	job_title = Column(String)
	company = Column(String)
	status = Column(String, default="submitted")  # submitted, interview, rejected, accepted
	applied_at = Column(DateTime, default=datetime.utcnow)
	notes = Column(Text)