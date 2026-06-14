"""Profile module — centralizes user profile data from .env for form engine and handlers.

Usage:
    from app.agents.profile import get_profile
    profile = get_profile()
    # profile['first_name'], profile['email'], profile['phone'], etc.
"""

from typing import Dict, Any
from app.config.settings import settings


def get_profile() -> Dict[str, Any]:
    """Build a complete profile dict from settings/.env values."""
    first_name = settings.FIRST_NAME or settings.USER_NAME.split()[0] if settings.USER_NAME else ""
    last_name = settings.LAST_NAME or (
        " ".join(settings.USER_NAME.split()[1:]) if settings.USER_NAME and len(settings.USER_NAME.split()) > 1 else ""
    )
    full_name = f"{first_name} {last_name}".strip() or settings.USER_NAME

    return {
        "first_name": first_name,
        "last_name": last_name,
        "full_name": full_name,
        "email": settings.EMAIL or settings.LINKEDIN_EMAIL or settings.NAUKRI_EMAIL or "",
        "phone": settings.PHONE,
        "location": settings.LOCATION,
        "linkedin_url": settings.LINKEDIN_URL,
        "github_url": settings.GITHUB_URL,
        "website": settings.WEBSITE,
        "total_experience": settings.TOTAL_EXPERIENCE or settings.EXPERIENCE,
        "notice_period": settings.NOTICE_PERIOD,
        "current_ctc": settings.CURRENT_CTC,
        "expected_ctc": settings.EXPECTED_CTC,
        "work_authorization": settings.WORK_AUTHORIZATION,
        "relocation": settings.RELOCATION,
        "sponsorship": settings.SPONSORSHIP,
        "cover_letter": settings.COVER_LETTER,
        "resume_path": settings.RESUME_PATH,
        "target_roles": settings.TARGET_ROLES,
        "target_locations": settings.TARGET_LOCATION,
    }


def get_profile_summary() -> str:
    """Return a human-readable summary of the profile."""
    p = get_profile()
    lines = [
        "Profile Summary",
        "-" * 40,
        f"Name: {p['full_name']}",
        f"Email: {p['email']}",
        f"Phone: {p['phone']}",
        f"Location: {p['location']}",
        f"Experience: {p['total_experience']} years",
        f"Notice Period: {p['notice_period']} days",
        f"Resume: {p['resume_path']}",
    ]
    return "\n".join(lines)
