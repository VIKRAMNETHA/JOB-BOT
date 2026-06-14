"""Application tracking service — built into the core application workflow.

Tracks every application attempt to both JSON and Excel automatically.
Called directly from apply_engine after each application.
"""

import json
import tempfile
import os
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.utils.logger import log

DATA_DIR = Path("data")
JSON_FILE = DATA_DIR / "applied_jobs.json"
EXCEL_FILE = DATA_DIR / "job_applications.xlsx"

VALID_STATUSES = {"SUCCESS", "FAILED", "SKIPPED", "REQUIRES_MANUAL_ACTION"}

# ── File helpers ──────────────────────────────────────────────────────────

def _ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

def _load_json() -> List[Dict[str, Any]]:
    _ensure_dirs()
    if not JSON_FILE.exists():
        return []
    try:
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        log.warning(f"Could not load application history: {exc}")
        return []

def _save_json(records: List[Dict[str, Any]]) -> None:
    _ensure_dirs()
    try:
        # Write atomically to avoid partial writes / corruption
        fd, tmp_path = tempfile.mkstemp(dir=str(DATA_DIR), prefix="applied_jobs_", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(records, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, JSON_FILE)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
    except Exception as exc:
        log.error(f"Could not save application history: {exc}")

# ── Excel helpers ─────────────────────────────────────────────────────────

def _init_excel():
    """Create Excel workbook with Applications + Summary sheets."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill

        wb = Workbook()

        # Applications sheet
        ws = wb.active
        ws.title = "Applications"
        headers = ["Date", "Platform", "Company", "Job Title", "Status", "URL"]
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            cell.alignment = Alignment(horizontal="center")

        # Summary sheet
        summary = wb.create_sheet("Summary")
        summary.append(["Metric", "Value"])
        for cell in summary[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")

        summary.append(["Jobs Found", 0])
        summary.append(["Jobs Qualified", 0])
        summary.append(["Applications Attempted", 0])
        summary.append(["Applications Successful", 0])
        summary.append(["Applications Failed", 0])
        summary.append(["Success Rate", "0%"])

        for cell in summary["A"]:
            cell.font = Font(bold=True)

        wb.save(EXCEL_FILE)
        log.info(f"Excel workbook created: {EXCEL_FILE}")
    except Exception as exc:
        log.error(f"Could not create Excel workbook: {exc}")

def _append_to_excel(record: Dict[str, Any]):
    """Append a single record to the Applications sheet."""
    try:
        from openpyxl import load_workbook
        if not EXCEL_FILE.exists():
            _init_excel()
        wb = load_workbook(EXCEL_FILE)
        ws = wb["Applications"]
        ws.append([
            record.get("date", ""),
            record.get("platform", ""),
            record.get("company", ""),
            record.get("title", ""),
            record.get("status", ""),
            record.get("url", ""),
        ])
        wb.save(EXCEL_FILE)
    except ModuleNotFoundError:
        pass  # openpyxl not installed — JSON tracking is primary
    except Exception as exc:
        log.error(f"Could not append to Excel: {exc}")

def _update_summary_excel(stats: Dict[str, Any]):
    """Update the Summary sheet with computed stats."""
    try:
        from openpyxl import load_workbook
        if not EXCEL_FILE.exists():
            _init_excel()
        wb = load_workbook(EXCEL_FILE)
        ws = wb["Summary"]
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=2, max_col=2):
            for cell in row:
                cell.value = None
        ws["B2"] = stats.get("jobs_found", 0)
        ws["B3"] = stats.get("jobs_qualified", 0)
        ws["B4"] = stats.get("attempted", 0)
        ws["B5"] = stats.get("successful", 0)
        ws["B6"] = stats.get("failed", 0)
        ws["B7"] = f"{stats.get('success_rate', 0):.2f}%"
        wb.save(EXCEL_FILE)
    except ModuleNotFoundError:
        pass
    except Exception as exc:
        log.error(f"Could not update Excel summary: {exc}")

# ── Public API ────────────────────────────────────────────────────────────

def record_application(
    job: Dict[str, Any],
    status: str,
    error: str = "",
    screenshots: Optional[List[str]] = None,
    confirmation_url: str = "",
) -> None:
    """Record a single application outcome to JSON and Excel."""
    if status not in VALID_STATUSES:
        status = "FAILED"

    now = datetime.utcnow()
    # Clean screenshots: filter out nulls and empty strings
    clean_screenshots = [s for s in (screenshots or []) if s and str(s).strip()]
    entry = {
        "date": now.strftime("%Y-%m-%d %H:%M:%S"),
        "platform": job.get("source", ""),
        "company": job.get("company", ""),
        "title": job.get("title", ""),
        "url": job.get("url", ""),
        "status": status,
        "error": error or ("Unknown error" if status == "FAILED" else ""),
        "screenshots": clean_screenshots,
        "confirmation_url": confirmation_url or "",
        "timestamp": now.isoformat() + "Z",
    }

    # Update JSON
    records = _load_json()
    records.append(entry)
    _save_json(records)

    # Update Excel
    _append_to_excel(entry)
    _update_summary_excel(compute_stats(records))

    log.info(
        f"Application recorded: {entry['title']} @ {entry['company']} "
        f"({entry['platform']}) → {status}"
    )

def _normalize_url(url: str) -> str:
    """Strip tracking params to identify same job across different URLs."""
    from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
    try:
        parsed = urlparse(url)
        # Keep only essential params, remove tracking
        keep = {}
        for k, v in parse_qs(parsed.query).items():
            if k.lower() not in {"refid", "trackingid", "trk", "eb", "ebp", "ref", "source", "utm_source", "utm_medium", "utm_campaign", "currentjobid", "position", "pageNum", "start"}:
                keep[k] = v
        new_query = urlencode(keep, doseq=True)
        # normalize netloc to lowercase
        netloc = parsed.netloc.lower()
        return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, new_query, parsed.fragment))
    except Exception:
        return url

def is_already_applied(url: str, company: str = "", title: str = "") -> bool:
    """Duplicate protection — check by normalized URL or company+title match."""
    records = _load_json()
    norm_url = _normalize_url(url) if url else ""
    for rec in records:
        # Check 1: normalized URL match (if URL provided)
        if norm_url and _normalize_url(rec.get("url", "")) == norm_url:
            return True
        # Check 2: same company + title (catches reposts with different URLs)
        rec_company = rec.get("company", "").lower().strip()
        rec_title = rec.get("title", "").lower().strip()
        if company and title:
            if rec_company == company.lower().strip() and rec_title == title.lower().strip():
                return True
        else:
            # If caller didn't pass company/title, match if either matches existing record
            if company and rec_company == company.lower().strip():
                return True
            if title and rec_title == title.lower().strip():
                return True
    return False

def compute_stats(records: List[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Compute application statistics from all records."""
    if records is None:
        records = _load_json()

    today = datetime.utcnow().date().isoformat()
    attempted = len(records)
    successful = sum(1 for r in records if r.get("status") == "SUCCESS")
    failed = sum(1 for r in records if r.get("status") in ("FAILED", "REQUIRES_MANUAL_ACTION"))
    today_count = sum(1 for r in records if r.get("date", "").startswith(today))

    success_rate = (successful / attempted * 100) if attempted else 0.0

    return {
        "jobs_found": 0,  # populated by apply_engine
        "jobs_qualified": 0,  # populated by apply_engine
        "attempted": attempted,
        "successful": successful,
        "failed": failed,
        "today": today_count,
        "success_rate": round(success_rate, 2),
    }

def log_statistics(jobs_found: int = 0, jobs_qualified: int = 0) -> None:
    """Print application statistics to terminal."""
    stats = compute_stats()
    stats["jobs_found"] = jobs_found
    stats["jobs_qualified"] = jobs_qualified
    _update_summary_excel(stats)

    log.info("=" * 50)
    log.info("APPLICATION STATISTICS")
    log.info("=" * 50)
    log.info(f"Jobs Found:          {jobs_found}")
    log.info(f"Jobs Qualified:      {jobs_qualified}")
    log.info(f"Attempted:           {stats['attempted']}")
    log.info(f"Successful:          {stats['successful']}")
    log.info(f"Failed:              {stats['failed']}")
    log.info(f"Success Rate:        {stats['success_rate']}%")
    log.info(f"Applied Today:       {stats['today']}")
    log.info("=" * 50)

# ── Dashboard data ────────────────────────────────────────────────────────

def get_dashboard_stats(jobs_found: int = 0, jobs_qualified: int = 0) -> Dict[str, Any]:
    """Return comprehensive stats for the dashboard."""
    records = _load_json()
    stats = compute_stats(records)
    stats["jobs_found"] = jobs_found
    stats["jobs_qualified"] = jobs_qualified
    _update_summary_excel(stats)

    # Platform breakdown
    platforms = {}
    for r in records:
        p = r.get("platform", "unknown")
        if p not in platforms:
            platforms[p] = {"total": 0, "success": 0, "failed": 0, "skipped": 0}
        platforms[p]["total"] += 1
        s = r.get("status", "")
        if s == "SUCCESS":
            platforms[p]["success"] += 1
        elif s in ("FAILED", "REQUIRES_MANUAL_ACTION"):
            platforms[p]["failed"] += 1
        else:
            platforms[p]["skipped"] += 1

    # Daily trend (last 14 days)
    from datetime import datetime, timedelta
    today = datetime.utcnow().date()
    daily = {}
    for i in range(14, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        daily[d] = 0
    for r in records:
        date_str = r.get("date", "")[:10]
        if date_str in daily:
            daily[date_str] += 1

    # Recent applications (last 20)
    recent = sorted(records, key=lambda x: x.get("timestamp", ""), reverse=True)[:20]

    # Status breakdown
    status_counts = {
        "success": stats["successful"],
        "failed": stats["failed"],
        "skipped": max(0, stats["attempted"] - stats["successful"] - stats["failed"]),
        "total": stats["attempted"],
    }

def clear_history(remove_excel: bool = False) -> None:
    """Utility: clear JSON history (and optionally Excel) for testing or reset."""
    try:
        if JSON_FILE.exists():
            JSON_FILE.unlink()
        if remove_excel and EXCEL_FILE.exists():
            EXCEL_FILE.unlink()
        log.info("Application history cleared")
    except Exception as exc:
        log.error(f"Could not clear history: {exc}")

    return {
        "jobs_found": jobs_found,
        "jobs_qualified": jobs_qualified,
        "applied": stats["attempted"],
        "success": stats["successful"],
        "failed": stats["failed"],
        "success_rate": stats["success_rate"],
        "today": stats["today"],
        "platforms": platforms,
        "daily_trend": daily,
        "recent": recent,
        "status_counts": status_counts,
    }
