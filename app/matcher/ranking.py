"""Job ranking by composite score."""

from typing import List, Dict, Any
from app.matcher.job_score import composite_score

def rank_jobs(jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
	"""Sort jobs by composite score descending."""
	for job in jobs:
		job["composite_score"] = composite_score(job)
	return sorted(jobs, key=lambda x: x.get("composite_score", 0), reverse=True)