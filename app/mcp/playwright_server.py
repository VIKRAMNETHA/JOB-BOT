"""MCP Playwright server stub."""

from app.agents.browser_manager import BrowserManager
from app.utils.logger import log

def start_playwright_server():
	log.info("MCP Playwright server stub started")
	return {"status": "ok", "message": "stub"}