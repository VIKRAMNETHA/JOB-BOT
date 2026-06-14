"""Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class JobBase(BaseModel):
	title: str
	company: str
	location: Optional[str] = None
	experience: Optional[str] = None
	url: Optional[str] = None
	source: Optional[str] = "unknown"
	keyword: Optional[str] = None
	score: Optional[float] = 0.0
	status: Optional[str] = "new"

class JobCreate(JobBase):
	pass

class JobResponse(JobBase):
	id: int
	created_at: datetime
	updated_at: Optional[datetime] = None

	class Config:
		from_attributes = True

class ApplicationBase(BaseModel):
	job_id: int
	job_title: str
	company: str
	status: Optional[str] = "submitted"
	notes: Optional[str] = None

class ApplicationCreate(ApplicationBase):
	pass

class ApplicationResponse(ApplicationBase):
	id: int
	applied_at: datetime

	class Config:
		from_attributes = True