"""Composite job scoring logic."""

from typing import Dict, Any

def composite_score(job: Dict[str, Any]) -> float:
	"""Combine multiple scores into a single composite score."""
	score = job.get("score", 0.0)
	emb_score = job.get("embedding_score", 0.0)
	# Weighted average
	return round(0.7 * score + 0.3 * emb_score, 2)