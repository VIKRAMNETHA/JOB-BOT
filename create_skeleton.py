"""
Creates the job-agent-ai project skeleton under the script's base path.
Run: python3 create_skeleton.py
"""
import os
import json
from pathlib import Path

BASE = Path("/Users/vikramguntuka/job bot/job-agent-ai")

# mapping of relative file paths -> content
FILES = {
	"app/__init__.py": '"""app package"""',
	"app/main.py": '"""Entry point for the app."""\n\ndef main():\n\tprint(\"job-agent-ai skeleton created\")\n\nif __name__ == \"__main__\":\n\tmain()',
	# agents - linkedin
	"app/agents/__init__.py": '"""agents package"""',
	"app/agents/linkedin/__init__.py": '"""linkedin agent package"""',
	"app/agents/linkedin/login.py": '"""linkedin login placeholder"""\n\ndef login():\n\tpass',
	"app/agents/linkedin/search_jobs.py": '"""linkedin search_jobs placeholder"""\n\ndef search_jobs():\n\tpass',
	"app/agents/linkedin/apply_jobs.py": '"""linkedin apply_jobs placeholder"""\n\ndef apply_jobs():\n\tpass',
	"app/agents/linkedin/save_session.py": '"""linkedin save_session placeholder"""\n\ndef save_session():\n\tpass',
	"app/agents/linkedin/selectors.py": '"""linkedin selectors placeholder"""',
	# agents - naukri
	"app/agents/naukri/__init__.py": '"""naukri agent package"""',
	"app/agents/naukri/login.py": '"""naukri login placeholder"""\n\ndef login():\n\tpass',
	"app/agents/naukri/search_jobs.py": '"""naukri search_jobs placeholder"""\n\ndef search_jobs():\n\tpass',
	"app/agents/naukri/apply_jobs.py": '"""naukri apply_jobs placeholder"""\n\ndef apply_jobs():\n\tpass',
	"app/agents/naukri/save_session.py": '"""naukri save_session placeholder"""\n\ndef save_session():\n\tpass',
	"app/agents/naukri/selectors.py": '"""naukri selectors placeholder"""',
	"app/agents/browser_manager.py": '"""browser manager placeholder"""',
	"app/agents/apply_engine.py": '"""apply engine placeholder"""',
	# parsers
	"app/parsers/__init__.py": '"""parsers package"""',
	"app/parsers/resume_parser.py": '"""resume parser placeholder"""',
	"app/parsers/profile_builder.py": '"""profile builder placeholder"""',
	"app/parsers/skill_extractor.py": '"""skill extractor placeholder"""',
	"app/parsers/keyword_extractor.py": '"""keyword extractor placeholder"""',
	# matcher
	"app/matcher/__init__.py": '"""matcher package"""',
	"app/matcher/embedding_matcher.py": '"""embedding matcher placeholder"""',
	"app/matcher/job_score.py": '"""job score placeholder"""',
	"app/matcher/filters.py": '"""filters placeholder"""',
	"app/matcher/ranking.py": '"""ranking placeholder"""',
	# llm
	"app/llm/__init__.py": '"""llm package"""',
	"app/llm/local_llm.py": '"""local llm placeholder"""',
	"app/llm/prompts.py": '"""prompts placeholder"""',
	"app/llm/job_reasoner.py": '"""job reasoner placeholder"""',
	# mcp
	"app/mcp/__init__.py": '"""mcp package"""',
	"app/mcp/playwright_server.py": '"""playwright server placeholder"""',
	"app/mcp/tools.py": '"""tools placeholder"""',
	"app/mcp/config.py": '"""mcp config placeholder"""',
	# database
	"app/database/__init__.py": '"""database package"""',
	"app/database/db.py": '"""db placeholder"""',
	"app/database/models.py": '"""models placeholder"""',
	"app/database/repositories.py": '"""repositories placeholder"""',
	"app/database/schema.py": '"""schema placeholder"""',
	# scheduler
	"app/scheduler/__init__.py": '"""scheduler package"""',
	"app/scheduler/cron_jobs.py": '"""cron jobs placeholder"""',
	"app/scheduler/task_runner.py": '"""task runner placeholder"""',
	"app/scheduler/queue.py": '"""queue placeholder"""',
	# services
	"app/services/__init__.py": '"""services package"""',
	"app/services/job_service.py": '"""job service placeholder"""',
	"app/services/matching_service.py": '"""matching service placeholder"""',
	"app/services/apply_service.py": '"""apply service placeholder"""',
	# api
	"app/api/__init__.py": '"""api package"""',
	"app/api/routes.py": '"""routes placeholder"""',
	"app/api/auth.py": '"""auth placeholder"""',
	"app/api/server.py": '"""server placeholder"""',
	# storage
	"app/storage/__init__.py": '"""storage package"""',
	"app/storage/linkedin_session.json": json.dumps({}, indent=2),
	"app/storage/naukri_session.json": json.dumps({}, indent=2),
	"app/storage/parsed_resume.json": json.dumps({}, indent=2),
	"app/storage/user_profile.json": json.dumps({}, indent=2),
	# utils
	"app/utils/__init__.py": '"""utils package"""',
	"app/utils/logger.py": '"""logger placeholder"""',
	"app/utils/helpers.py": '"""helpers placeholder"""',
	"app/utils/constants.py": '"""constants placeholder"""',
	"app/utils/validators.py": '"""validators placeholder"""',
	# config
	"app/config/__init__.py": '"""config package"""',
	"app/config/settings.py": '"""settings placeholder"""',
	# top-level files
	"resumes/vikram_resume.pdf": "",  # placeholder empty file
	"logs/app.log": "",
	"logs/errors.log": "",
	"logs/applied_jobs.log": "",
	"screenshots/linkedin/.gitkeep": "",
	"screenshots/naukri/.gitkeep": "",
	"data/skills.json": json.dumps([], indent=2),
	"data/job_history.json": json.dumps([], indent=2),
	"data/applied_jobs.json": json.dumps([], indent=2),
	"tests/test_linkedin.py": '"""tests placeholder for linkedin"""',
	"tests/test_naukri.py": '"""tests placeholder for naukri"""',
	"tests/test_matching.py": '"""tests placeholder for matching"""',
	"tests/test_parser.py": '"""tests placeholder for parser"""',
	".env": "# add environment variables here\n",
	".gitignore": "venv/\n__pycache__/\n.DS_Store\n.env\n",
	"requirements.txt": "# add project dependencies\n",
	"Dockerfile": "# Dockerfile placeholder\n",
	"docker-compose.yml": "# docker-compose placeholder\n",
	"README.md": "# job-agent-ai\n\nSkeleton generated by create_skeleton.py\n",
	"start.sh": "#!/usr/bin/env bash\npython3 \"${PWD}/create_skeleton.py\"\n",
}

def ensure_parent(path: Path):
	path.parent.mkdir(parents=True, exist_ok=True)

def write_file(path: Path, content: str):
	ensure_parent(path)
	# write binary for pdf placeholder, others as text
	if path.suffix == ".pdf":
		path.write_bytes(b"")
	else:
		path.write_text(content, encoding="utf-8")

def main():
	print(f"Creating skeleton under: {BASE}")
	for rel, content in FILES.items():
		target = BASE / rel
		write_file(target, content)
	print("Skeleton creation complete.")

if __name__ == "__main__":
	main()
