"""Profile builder to create a structured user profile from parsed resume text."""

from typing import Dict, Any
from app.config.settings import settings
from app.parsers.skill_extractor import extract_skills
from app.parsers.keyword_extractor import extract_keywords

def build_profile(resume_text: str) -> Dict[str, Any]:
	"""Build a profile dictionary from resume text."""
	profile = {
		"name": settings.USER_NAME,
		"target_roles": settings.TARGET_ROLES,
		"target_locations": settings.TARGET_LOCATION,
		"experience": settings.EXPERIENCE,
		"skills": extract_skills(resume_text),
		"keywords": extract_keywords(resume_text),
		"raw_text": resume_text,
	}
	return profile