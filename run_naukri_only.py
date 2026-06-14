"""Run Naukri search + apply only."""
import sys
sys.path.insert(0, "/Users/vikramguntuka/job bot/job-agent-ai")

from app.agents.naukri.search_jobs import search_jobs
from app.agents.naukri.apply_jobs import apply_jobs

print("Searching Naukri...")
jobs = search_jobs(keywords=["AI Engineer", "ML Engineer"], locations=["Hyderabad", "Bangalore"], max_pages=1)
print(f"Found {len(jobs)} jobs")

if jobs:
    print(f"Applying to first {min(3, len(jobs))} jobs...")
    applied = apply_jobs(jobs[:3], max_applications=3)
    print(f"Successfully applied to {len(applied)} jobs")
else:
    print("No jobs found")
