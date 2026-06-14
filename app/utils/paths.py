"""Centralized, absolute filesystem paths.

All runtime paths are resolved from the project root so the agent behaves the
same regardless of the current working directory. Importing this module also
guarantees the writable directories exist.
"""

from pathlib import Path

# app/utils/paths.py -> app/utils -> app -> project root
BASE_DIR = Path(__file__).resolve().parent.parent.parent

STORAGE_DIR = BASE_DIR / "storage"
DATA_DIR = BASE_DIR / "data"
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
DEBUG_DIR = BASE_DIR / "debug"
RESUMES_DIR = BASE_DIR / "resumes"

LINKEDIN_SESSION_FILE = STORAGE_DIR / "linkedin_session.json"
NAUKRI_SESSION_FILE = STORAGE_DIR / "naukri_session.json"
CREDENTIALS_FILE = STORAGE_DIR / "credentials.json"

DB_PATH = DATA_DIR / "job_agent.db"


def ensure_dirs() -> None:
	"""Create the writable directories the agent expects."""
	for d in (STORAGE_DIR, DATA_DIR, SCREENSHOTS_DIR, DEBUG_DIR):
		d.mkdir(parents=True, exist_ok=True)


# Create the directories on import so callers never hit a missing-dir error.
ensure_dirs()
