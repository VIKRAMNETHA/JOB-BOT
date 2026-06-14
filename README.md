# Job Agent AI

Automated job search and application agent for LinkedIn and Naukri.

## Features

- **LinkedIn Agent**: Login, search jobs, and apply via Easy Apply
- **Naukri Agent**: Login, search jobs, and one-click apply
- **Resume Parser**: Extract text and skills from PDF resumes
- **Job Matching**: Score and filter jobs by role, location, and experience
- **Database**: SQLite-backed storage for jobs and applications
- **API**: FastAPI server for monitoring and triggering jobs
- **Scheduler**: Periodic background search and apply tasks

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
playwright install
```

2. Configure environment variables in `.env`:
```env
LINKEDIN_EMAIL=your_email
LINKEDIN_PASSWORD=your_password
NAUKRI_EMAIL=your_email
NAUKRI_PASSWORD=your_password
USER_NAME=Your Name
TARGET_ROLES=Python Developer,Software Engineer
TARGET_LOCATION=Remote,Bangalore
EXPERIENCE=3
HEADLESS=true
```

3. Initialize the database (done automatically on API startup) or run:
```bash
python3 -c "from app.database.db import init_db; init_db()"
```

## Usage

### Run the CLI agent
```bash
python3 app/main.py
```

### Run the API server
`create_app` is an application factory, so the `--factory` flag is required:
```bash
python3 -m uvicorn app.api.server:create_app --factory --reload --port 8000
```

### Run tests
```bash
python3 -m unittest discover tests/ -v
```

## Project Structure

- `app/agents/` - Playwright-based browser automation for LinkedIn & Naukri
- `app/parsers/` - Resume parsing, skill extraction, and profile building
- `app/matcher/` - Job scoring, filtering, and ranking
- `app/services/` - Business logic (job service, matching, apply tracking)
- `app/database/` - SQLAlchemy models, schemas, and repositories
- `app/api/` - FastAPI routes and server
- `app/scheduler/` - Background task runner and cron jobs
- `app/llm/` - LLM integration stubs and prompt templates
- `app/mcp/` - MCP (Model Context Protocol) stubs
