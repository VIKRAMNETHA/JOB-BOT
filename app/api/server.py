"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from app.database.db import init_db
from app.api.routes import router
from app.utils.paths import SCREENSHOTS_DIR, ensure_dirs

def create_app() -> FastAPI:
	"""Create and configure the FastAPI application."""
	app = FastAPI(
		title="Job Agent AI",
		description="Automated job search and application API",
		version="0.1.0"
	)

	# CORS: `allow_origins=["*"]` together with `allow_credentials=True` is
	# rejected by browsers, so credentials are disabled with the wildcard.
	# Override the allowed origins via the CORS_ORIGINS env var (comma-separated)
	# to enable credentialed requests from specific front-ends.
	import os

	cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
	app.add_middleware(
		CORSMiddleware,
		allow_origins=cors_origins or ["*"],
		allow_credentials=bool(cors_origins),
		allow_methods=["*"],
		allow_headers=["*"],
	)

	ensure_dirs()

	@app.on_event("startup")
	def on_startup():
		init_db()

	# Dashboard page (served at root path for easy access)
	from app.api.routes import DASHBOARD_HTML
	from fastapi.responses import HTMLResponse

	@app.get("/", response_class=HTMLResponse, include_in_schema=False)
	def root_dashboard():
		return DASHBOARD_HTML

	@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
	def dashboard_page():
		return DASHBOARD_HTML

	# Serve screenshots directory (created above via ensure_dirs)
	app.mount("/screenshots", StaticFiles(directory=str(SCREENSHOTS_DIR)), name="screenshots")

	app.include_router(router, prefix="/api/v1")
	return app