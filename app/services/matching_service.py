"""Matching service to compute job relevance and filter roles."""

from typing import List, Dict, Any
from app.config.settings import settings
from app.utils.logger import log

def compute_match_score(job: Dict[str, Any], profile: Dict[str, Any]) -> float:
	"""Compute a simple match score between a job and candidate profile."""
	score = 0.0
	job_title = job.get("title", "").lower()
	job_location = job.get("location", "").lower()

	# Role keyword match
	for role in profile.get("target_roles", settings.TARGET_ROLES):
		if role.lower() in job_title:
			score += 0.5

	# Location match
	for loc in profile.get("target_locations", settings.TARGET_LOCATION):
		if loc.lower() in job_location:
			score += 0.3

	# Experience match (simplified)
	job_exp = job.get("experience", "").lower()
	user_exp = profile.get("experience", settings.EXPERIENCE)
	if user_exp and user_exp in job_exp:
		score += 0.2

	return min(score, 1.0)

def filter_matching_jobs(
	jobs: List[Dict[str, Any]],
	profile: Dict[str, Any],
	threshold: float = 0.3
) -> List[Dict[str, Any]]:
	"""Filter and score jobs, returning only those above the threshold."""
	matched = []
	for job in jobs:
		score = compute_match_score(job, profile)
		job["score"] = round(score, 2)
		if score >= threshold:
			matched.append(job)
	matched.sort(key=lambda x: x["score"], reverse=True)
	log.info(f"Matched {len(matched)} jobs above threshold {threshold}")
	return matched