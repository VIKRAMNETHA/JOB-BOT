"""Semantic embedding matcher using sentence-transformers.

Compares resume text vs job description using all-MiniLM-L6-v2
and returns a 0-100 match score.
"""

from typing import List, Dict, Any, Optional
from app.utils.logger import log

# Lazy-loaded model singleton
_model = None


def _job_text(job: Dict[str, Any]) -> str:
    """Build the text used to represent a job for matching.

    Uses the full job description when available (the strongest signal) and
    falls back to title/company/location metadata otherwise.
    """
    parts = [
        job.get("title", ""),
        job.get("company", ""),
        job.get("location", ""),
        job.get("description", "") or job.get("summary", ""),
    ]
    return ". ".join(p for p in parts if p)

def _load_model():
    """Lazy-load the sentence-transformers model."""
    global _model
    if _model is not None:
        return _model
    try:
        from sentence_transformers import SentenceTransformer
        log.info("Loading sentence-transformers model all-MiniLM-L6-v2...")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        log.info("Model loaded successfully")
        return _model
    except Exception as exc:
        log.error(f"Failed to load sentence-transformers: {exc}")
        return None

def compute_similarity(text1: str, text2: str) -> float:
    """Compute semantic similarity (0.0 - 1.0) between two texts.

    Falls back to keyword overlap if sentence-transformers is unavailable.
    """
    if not text1 or not text2:
        return 0.0

    model = _load_model()
    if model is None:
        # Fallback: simple keyword overlap
        import math
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        intersection = words1 & words2
        if not intersection:
            return 0.0
        return len(intersection) / (math.sqrt(len(words1)) * math.sqrt(len(words2)))

    embeddings = model.encode([text1, text2], convert_to_tensor=True)
    from sentence_transformers.util import cos_sim
    score = float(cos_sim(embeddings[0], embeddings[1]))
    # Clamp to 0-1
    return max(0.0, min(1.0, score))

def match_jobs_to_profile(
    jobs: List[Dict[str, Any]],
    profile_text: str
) -> List[Dict[str, Any]]:
    """Score jobs against a profile text using semantic similarity.

    Returns jobs with 'embedding_score' (0-100) added.
    """
    if not jobs or not profile_text:
        return jobs

    model = _load_model()
    if model is None:
        # Fallback keyword scoring
        scored = []
        for job in jobs:
            score = compute_similarity(_job_text(job), profile_text)
            job["embedding_score"] = round(score * 100, 1)
            scored.append(job)
        return scored

    # Batch encode for efficiency
    job_texts = [_job_text(job) for job in jobs]

    log.info(f"Computing embeddings for {len(job_texts)} jobs...")
    embeddings_jobs = model.encode(job_texts, convert_to_tensor=True, show_progress_bar=False)
    embedding_profile = model.encode(profile_text, convert_to_tensor=True)

    from sentence_transformers.util import cos_sim
    similarities = cos_sim(embeddings_jobs, embedding_profile).cpu().numpy().flatten()

    scored = []
    for job, sim in zip(jobs, similarities):
        score = float(max(0.0, min(1.0, sim)))
        job["embedding_score"] = round(score * 100, 1)
        scored.append(job)

    # Sort by score descending
    scored.sort(key=lambda x: x.get("embedding_score", 0), reverse=True)
    log.info(f"Top match score: {scored[0]['embedding_score'] if scored else 0}")
    return scored

def classify_score(score: float) -> str:
    """Classify a 0-100 match score into an action.

    - score >= 80: auto apply
    - 60 <= score < 80: save for review
    - score < 60: reject
    """
    if score >= 80:
        return "auto_apply"
    if score >= 60:
        return "review"
    return "reject"