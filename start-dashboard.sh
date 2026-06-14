#!/bin/bash
# Kill any existing server on port 8080, then start fresh
lsof -ti:8080 | xargs kill -9 2>/dev/null
sleep 1
cd "/Users/vikramguntuka/job bot/job-agent-ai"
PYTHONPATH="/Users/vikramguntuka/job bot/job-agent-ai" python3 -m uvicorn app.api.server:create_app --host 0.0.0.0 --port 8080 --factory
