"""Scheduler using the `schedule` library."""

import time
import threading
from app.utils.logger import log
from app.scheduler.task_runner import run_search_pipeline, run_apply_pipeline

schedule_thread = None
running = False

def setup_schedule(profile: dict, search_interval_minutes: int = 60, apply_interval_minutes: int = 120):
	"""Set up periodic search and apply tasks."""
	import schedule
	schedule.every(search_interval_minutes).minutes.do(lambda: run_search_pipeline(profile))
	schedule.every(apply_interval_minutes).minutes.do(lambda: run_apply_pipeline([]))
	log.info(f"Scheduled search every {search_interval_minutes}m, apply every {apply_interval_minutes}m")

def start_scheduler(profile: dict):
	"""Start the scheduler in a background thread."""
	global running, schedule_thread
	if running:
		log.warning("Scheduler is already running")
		return
	running = True
	setup_schedule(profile)
	import schedule
	def loop():
		while running:
			schedule.run_pending()
			time.sleep(1)
	schedule_thread = threading.Thread(target=loop, daemon=True)
	schedule_thread.start()
	log.info("Scheduler thread started")

def stop_scheduler():
	"""Stop the scheduler thread."""
	global running
	running = False
	log.info("Scheduler stopped")