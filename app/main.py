import argparse

from app.utils.logger import log
from app.config.settings import settings


def start():
	log.info(
		f"""
		User:{settings.USER_NAME}

		Roles:
		{settings.TARGET_ROLES}

		Locations:
		{settings.TARGET_LOCATION}
		"""
	)
	log.info("Job Agent Started")


def main():
	from app.agents.apply_engine import run_agent

	parser = argparse.ArgumentParser(description="Job Agent AI")
	parser.add_argument(
		"--run",
		action="store_true",
		help="Run the full search + apply pipeline",
	)
	parser.add_argument(
		"--resume",
		default="resumes/vikram_resume.pdf",
		help="Path to resume PDF",
	)
	parser.add_argument(
		"--max-applications",
		type=int,
		default=5,
		help="Max applications to submit",
	)
	args = parser.parse_args()

	start()

	if args.run:
		log.info("Running agent pipeline...")
		result = run_agent(
			resume_path=args.resume,
			max_applications=args.max_applications,
		)
		log.info(
			f"Pipeline complete. Found: {result.get('total_jobs', 0)}, "
			f"Applied: {result.get('applications_submitted', 0)}"
		)


if __name__ == "__main__":
	main()