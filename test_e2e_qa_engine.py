#!/usr/bin/env python3
"""End-to-end test: Apply to 1 LinkedIn job with Q&A engine verification.

Temporarily bypasses duplicate check so we can test the new Q&A engine
on a real job application.

Usage: python3 test_e2e_qa_engine.py
"""

import logging
import sys
from pathlib import Path

# Setup logging to see Q&A engine output
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    handlers=[
        logging.FileHandler("logs/test_e2e.log", mode="w"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)

# ── Temporarily patch duplicate check ───────────────────────────────────
from app.services import application_tracker
from app.agents import apply_engine

_orig_is_already_applied = application_tracker.is_already_applied
_orig_is_already_applied_engine = apply_engine.is_already_applied

def _test_is_already_applied(url: str, company: str = "", title: str = "") -> bool:
    """Allow one new application per test run."""
    return False  # Bypass entirely for this test

application_tracker.is_already_applied = _test_is_already_applied
apply_engine.is_already_applied = _test_is_already_applied
log.info("[TEST] Duplicate check BYPASSED for 1-job test")

# ── Run the engine ──────────────────────────────────────────────────────
from app.agents.apply_engine import run_agent

log.info("=" * 70)
log.info("[TEST] Starting E2E Q&A Engine Test — 1 job, HEADLESS=False")
log.info("Watch the browser window — experience questions SHOULD be filled")
log.info("=" * 70)

try:
    result = run_agent(
        resume_path="resumes/VIKRAM_GUNTUKA_RESUME.pdf",
        max_applications=1,
    )

    # ── Results ───────────────────────────────────────────────────────
    log.info("=" * 70)
    log.info("[TEST] RESULTS")
    log.info("=" * 70)
    log.info(f"Status: {result.get('status', 'unknown')}")
    log.info(f"Jobs found: {result.get('jobs_found', 0)}")
    log.info(f"Applications submitted: {result.get('applications_submitted', 0)}")
    log.info(f"Applied jobs: {len(result.get('applied_jobs', []))}")

    # Check for Q&A engine evidence in log
    log_file = Path("logs/test_e2e.log")
    if log_file.exists():
        content = log_file.read_text()
        qa_hits = content.count("[QA]")
        log.info(f"Q&A Engine log entries: {qa_hits}")
        if qa_hits > 0:
            log.info("✅ Q&A ENGINE WAS ACTIVE")
            # Extract key Q&A lines
            for line in content.split("\n"):
                if "[QA]" in line and ("Question" in line or "Filled" in line or "Answer" in line):
                    log.info(f"   {line.strip()}")
        else:
            log.warning("⚠️  NO Q&A ENGINE LOGS FOUND — engine may not have triggered")

except Exception as exc:
    log.error(f"[TEST] Exception: {exc}", exc_info=True)

finally:
    # ── Restore duplicate check ─────────────────────────────────────
    application_tracker.is_already_applied = _orig_is_already_applied
    apply_engine.is_already_applied = _orig_is_already_applied_engine
    log.info("[TEST] Duplicate check RESTORED")
    log.info("=" * 70)
