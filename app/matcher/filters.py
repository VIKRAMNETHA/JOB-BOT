"""Job filtering utilities."""

from typing import List, Dict, Any

def filter_by_source(jobs: List[Dict[str, Any]], source: str) -> List[Dict[str, Any]]:
	"""Filter jobs by source (e.g., linkedin, naukri)."""
	return [j for j in jobs if j.get("source") == source]

def filter_by_company(jobs: List[Dict[str, Any]], company: str) -> List[Dict[str, Any]]:
	"""Filter jobs by company name (case-insensitive substring match)."""
	return [j for j in jobs if company.lower() in j.get("company", "").lower()]

def filter_by_location(jobs: List[Dict[str, Any]], location: str) -> List[Dict[str, Any]]:
	"""Filter jobs by location (case-insensitive substring match)."""
	return [j for j in jobs if location.lower() in j.get("location", "").lower()]

def filter_by_score(jobs: List[Dict[str, Any]], min_score: float) -> List[Dict[str, Any]]:
	"""Filter jobs by minimum match score."""
	return [j for j in jobs if j.get("score", 0) >= min_score]