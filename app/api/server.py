"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from app.database.db import init_db
from app.api.routes import router

def create_app() -> FastAPI:
	"""Create and configure the FastAPI application."""
	app = FastAPI(
		title="Job Agent AI",
		description="Automated job search and application API",
		version="0.1.0"
	)

	app.add_middleware(
		CORSMiddleware,
		allow_origins=["*"],
		allow_credentials=True,
		allow_methods=["*"],
		allow_headers=["*"],
	)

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

	# Serve screenshots directory
	app.mount("/screenshots", StaticFiles(directory="screenshots"), name="screenshots")

	app.include_router(router, prefix="/api/v1")
	return app