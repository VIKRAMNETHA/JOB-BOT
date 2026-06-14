"""Application Router — detects platform from URL and routes to the correct handler.

Plugin-based architecture: new platforms can be added by registering a new handler.
"""

from typing import Dict, Any, Optional, Callable
from urllib.parse import urlparse
from app.utils.logger import log

# ── Platform detection rules ──────────────────────────────────────────────

PLATFORM_PATTERNS: Dict[str, list] = {
    "linkedin": ["linkedin.com", "linkedin.jobs"],
    "naukri": ["naukri.com"],
    "greenhouse": ["greenhouse.io", "boards.greenhouse.io"],
    "lever": ["lever.co", "jobs.lever.co"],
    "ashby": ["ashbyhq.com", "jobs.ashbyhq.com"],
    "workday": ["myworkdayjobs.com", "workday.com"],
    "icims": ["icims.com"],
    "taleo": ["taleo.net"],
    "successfactors": ["successfactors.com", "sap.com"],
    "smartrecruiters": ["smartrecruiters.com"],
    "bamboohr": ["bamboohr.com"],
    "recruitee": ["recruitee.com"],
}

# ── Handler registry (lazy-loaded) ──────────────────────────────────────────

_HANDLERS: Dict[str, Any] = {}


def _lazy_load_handler(platform: str) -> Optional[Any]:
    """Import handler module on first use to avoid circular deps."""
    if platform in _HANDLERS:
        return _HANDLERS[platform]

    try:
        if platform == "linkedin":
            from app.agents.handlers.linkedin_handler import LinkedInHandler
            _HANDLERS[platform] = LinkedInHandler()
        elif platform == "naukri":
            from app.agents.handlers.naukri_handler import NaukriHandler
            _HANDLERS[platform] = NaukriHandler()
        elif platform == "greenhouse":
            from app.agents.handlers.greenhouse_handler import GreenhouseHandler
            _HANDLERS[platform] = GreenhouseHandler()
        elif platform == "lever":
            from app.agents.handlers.lever_handler import LeverHandler
            _HANDLERS[platform] = LeverHandler()
        elif platform == "ashby":
            from app.agents.handlers.ashby_handler import AshbyHandler
            _HANDLERS[platform] = AshbyHandler()
        elif platform == "workday":
            from app.agents.handlers.workday_handler import WorkdayHandler
            _HANDLERS[platform] = WorkdayHandler()
        elif platform == "generic":
            from app.agents.handlers.generic_handler import GenericHandler
            _HANDLERS[platform] = GenericHandler()
        else:
            log.warning(f"No handler registered for platform: {platform}")
            return None
        return _HANDLERS[platform]
    except Exception as exc:
        log.error(f"Failed to load handler for {platform}: {exc}")
        return None


# ── Public API ─────────────────────────────────────────────────────────────

def detect_platform(url: str) -> str:
    """Detect platform from job URL.

    Returns one of: linkedin, naukri, greenhouse, lever, ashby, workday,
    icims, taleo, successfactors, smartrecruiters, bamboohr, recruitee, generic.
    """
    url_lower = url.lower()
    parsed = urlparse(url_lower)
    hostname = parsed.netloc or parsed.path

    for platform, domains in PLATFORM_PATTERNS.items():
        for domain in domains:
            if domain in hostname:
                log.info(f"[ROUTER] Detected platform '{platform}' from URL: {url}")
                return platform

    log.info(f"[ROUTER] Unknown platform — using generic handler for: {url}")
    return "generic"


def route(job: Dict[str, Any], page, profile: Dict[str, Any]) -> Dict[str, Any]:
    """Main entry point: detect platform and delegate to handler.

    Args:
        job: dict with keys like title, company, url, source
        page: Playwright Page object
        profile: dict of user profile data (name, email, phone, etc.)

    Returns:
        dict with status, error, screenshots, etc.
    """
    url = job.get("url", "")
    if not url:
        return {"status": "SKIPPED", "error": "No URL", "job": job}

    platform = detect_platform(url)
    handler = _lazy_load_handler(platform)

    if not handler:
        return {"status": "SKIPPED", "error": f"No handler for {platform}", "job": job}

    log.info(f"[ROUTER] Delegating '{job.get('title', '?')}' to {platform} handler")
    return handler.apply(job, page, profile)


def list_supported_platforms() -> list:
    """Return list of supported platform names."""
    return list(PLATFORM_PATTERNS.keys()) + ["generic"]


def register_handler(platform: str, handler_instance: Any) -> None:
    """Register a custom handler at runtime (plugin API).

    Example:
        router.register_handler("custom_ats", MyCustomHandler())
    """
    _HANDLERS[platform] = handler_instance
    log.info(f"[ROUTER] Registered custom handler for: {platform}")
