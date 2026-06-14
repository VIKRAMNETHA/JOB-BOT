"""Apply engine — Router-based architecture.

Workflow:
    Search Job → Open Job → Detect Platform → Route to Handler → Apply → Track

Supports:
    Phase 1: LinkedIn Easy Apply, Naukri Direct Apply
    Phase 2: Greenhouse, Lever, Ashby (stubs)
    Phase 3: Workday (stub)
    Phase 4: Generic career sites (stub)
"""

import json
from typing import List, Dict, Any

from app.utils.logger import log
from app.config.settings import settings
from app.parsers.resume_parser import parse_resume
from app.services.application_tracker import log_statistics, is_already_applied
from app.agents.profile import get_profile

try:
    from playwright.sync_api import sync_playwright
except Exception:
    sync_playwright = None


def _pick_core_roles() -> List[str]:
    """Use only the core roles from .env, not expanded terms."""
    roles = settings.TARGET_ROLES or ["AI Engineer", "ML Engineer", "Python Developer"]
    return roles[:5]


def run_agent(resume_path: str = None, max_applications: int = 5) -> Dict[str, Any]:
    """Main pipeline: Search → Queue → Route → Apply → Track."""
    from app.agents.linkedin.search_jobs import search_jobs as linkedin_search
    from app.agents.naukri.search_jobs import search_jobs as naukri_search
    from app.agents.application_router import detect_platform, route, list_supported_platforms

    log.info("=" * 60)
    log.info("Starting Apply Engine — Router Architecture")
    log.info(f"Supported platforms: {list_supported_platforms()}")
    log.info("=" * 60)

    # Build profile from .env
    profile = get_profile()
    if resume_path:
        profile["resume_path"] = resume_path
    log.info(f"Profile loaded: {profile.get('full_name', 'Unknown')}")

    # Optional resume parse
    if resume_path:
        parsed = parse_resume(resume_path)
        if not parsed.get("error"):
            log.info(f"Resume parsed: {resume_path}")
        else:
            log.warning(f"Resume parse failed: {parsed.get('error')}")

    search_terms = _pick_core_roles()
    locations = settings.TARGET_LOCATION or ["Hyderabad", "Bangalore", "Remote"]
    log.info(f"Search terms: {search_terms}")
    log.info(f"Locations: {locations}")

    # ── SEARCH PHASE ───────────────────────────────────────────────────
    log.info("=" * 60)
    log.info("PHASE 1: SEARCH")
    log.info("=" * 60)

    linkedin_jobs: List[Dict[str, Any]] = []
    naukri_jobs: List[Dict[str, Any]] = []

    try:
        log.info("[LinkedIn] Searching...")
        jobs = linkedin_search(keywords=search_terms, locations=locations, max_pages=2, max_total=25)
        log.info(f"[LinkedIn] Found: {len(jobs)}")
        for j in jobs:
            j["source_platform"] = "linkedin"
        linkedin_jobs.extend(jobs)
    except Exception as exc:
        log.error(f"[LinkedIn] Search failed: {exc}")

    try:
        log.info("[Naukri] Searching...")
        jobs = naukri_search(keywords=search_terms, locations=locations, max_pages=2, max_total=25)
        log.info(f"[Naukri] Found: {len(jobs)}")
        for j in jobs:
            j["source_platform"] = "naukri"
        naukri_jobs.extend(jobs)
    except Exception as exc:
        log.error(f"[Naukri] Search failed: {exc}")

    # Sequential pipeline: LinkedIn first, then Naukri
    all_jobs = linkedin_jobs + naukri_jobs
    log.info(f"Total jobs collected: {len(all_jobs)} (LinkedIn: {len(linkedin_jobs)}, Naukri: {len(naukri_jobs)})")
    if not all_jobs:
        log.warning("No jobs found — ending pipeline")
        return {"total_jobs": 0, "applications_submitted": 0}

    # ── APPLY PHASE (Router) ───────────────────────────────────────────
    log.info("=" * 60)
    log.info("PHASE 2: APPLY")
    log.info("=" * 60)

    if not sync_playwright:
        log.error("Playwright not installed — cannot apply")
        return {"total_jobs": len(all_jobs), "applications_submitted": 0}

    applications_submitted = 0
    applied_jobs: List[Dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=settings.HEADLESS,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--disable-geolocation",
                    "--disable-notifications",
                    "--disable-popup-blocking",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ]
            )
            ctx_kwargs = {
                "viewport": {"width": 1280, "height": 720},
                "user_agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                # Block all permission prompts
                "permissions": [],
                "geolocation": None,
            }
            # Load both platform sessions for authenticated job pages.
            # Playwright only accepts a single storage_state, so merge the
            # cookies/origins from every available session file into one dict.
            from app.utils.paths import LINKEDIN_SESSION_FILE, NAUKRI_SESSION_FILE

            merged_state = {"cookies": [], "origins": []}
            loaded_any = False
            for sfile in (LINKEDIN_SESSION_FILE, NAUKRI_SESSION_FILE):
                if sfile.exists():
                    try:
                        state = json.loads(sfile.read_text(encoding="utf-8"))
                        merged_state["cookies"].extend(state.get("cookies", []))
                        merged_state["origins"].extend(state.get("origins", []))
                        loaded_any = True
                        log.info(f"[ENGINE] Loaded session: {sfile.name} "
                                 f"({len(state.get('cookies', []))} cookies)")
                    except Exception as exc:
                        log.warning(f"[ENGINE] Could not load session {sfile}: {exc}")
            if loaded_any:
                ctx_kwargs["storage_state"] = merged_state

            context = browser.new_context(**ctx_kwargs)
            page = context.new_page()

            # ── Setup popup / dialog / permission handlers ─────────────
            # Auto-dismiss dialogs, popups, permission requests
            page.on("dialog", lambda dialog: dialog.dismiss())
            page.on("popup", lambda popup: popup.close())

            # Handle permission prompts (geolocation, notifications, etc.)
            context.grant_permissions([], origin="https://www.linkedin.com")
            context.grant_permissions([], origin="https://www.naukri.com")

            log.info("[ENGINE] Browser configured: permissions blocked, popups dismissed, dialogs auto-closed")

            for job in all_jobs[:max_applications]:
                url = job.get("url", "")
                if not url:
                    continue
                if is_already_applied(url, company=job.get('company',''), title=job.get('title','')):
                    log.info(f"[SKIP] Already applied: {job.get('title', '?')} @ {job.get('company', '?')}")
                    continue

                platform = detect_platform(url)
                log.info(f"[{platform.upper()}] Applying: {job.get('title', '?')} @ {job.get('company', '?')}")

                result = route(job, page, profile)
                if result.get("status") == "SUCCESS":
                    applications_submitted += 1
                    applied_jobs.append(job)

            browser.close()
    except Exception as exc:
        log.error(f"Apply phase failed: {exc}")

    # ── STATS ──────────────────────────────────────────────────────────
    log_statistics(jobs_found=len(all_jobs), jobs_qualified=len(all_jobs))
    log.info("=" * 60)
    log.info(f"PIPELINE COMPLETE — Applied: {applications_submitted} / {len(all_jobs)} jobs")
    log.info("=" * 60)
    return {
        "total_jobs": len(all_jobs),
        "applications_submitted": applications_submitted,
        "applied_jobs": applied_jobs,
    }