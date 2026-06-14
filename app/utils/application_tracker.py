"""Application status tracker.

Tracks job application outcomes to data/applied_jobs.json.
"""

import json
from datetime import datetime
from typing import Dict, Any, List
from app.utils.logger import log
from app.utils.paths import DATA_DIR

DATA_FILE = DATA_DIR / "applied_jobs.json"

VALID_STATUSES = {"SUCCESS", "FAILED", "SKIPPED", "REQUIRES_MANUAL_ACTION"}

def _ensure_data_dir():
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

def load_applications() -> List[Dict[str, Any]]:
    """Load existing application records."""
    _ensure_data_dir()
    if not DATA_FILE.exists():
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        log.warning(f"Could not load application history: {exc}")
        return []

def save_applications(records: List[Dict[str, Any]]) -> None:
    """Save application records to disk."""
    _ensure_data_dir()
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, ensure_ascii=False)
    except Exception as exc:
        log.error(f"Could not save application history: {exc}")

def record_application(
    job: Dict[str, Any],
    status: str,
    error: str = "",
    screenshot: str = "",
) -> None:
    """Record a single application outcome.

    Args:
        job: Job dict with title, company, url.
        status: One of SUCCESS, FAILED, SKIPPED, REQUIRES_MANUAL_ACTION.
        error: Optional error message.
        screenshot: Optional screenshot path.
    """
    if status not in VALID_STATUSES:
        status = "FAILED"

    records = load_applications()

    entry = {
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "url": job.get("url", ""),
        "source": job.get("source", ""),
        "status": status,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "error": error,
        "screenshot": screenshot,
    }

    records.append(entry)
    save_applications(records)
    log.info(f"Application recorded: {entry['title']} @ {entry['company']} → {status}")

def is_already_applied(url: str) -> bool:
    """Check if a job URL has already been applied to successfully."""
    records = load_applications()
    for rec in records:
        if rec.get("url") == url and rec.get("status") == "SUCCESS":
            return True
    return False
