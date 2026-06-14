try:
	from loguru import logger
	import sys

	logger.remove()

	logger.add(
		sys.stdout,
		level="INFO"
	)

	logger.add(
		"logs/app.log",
		rotation="5 MB"
	)

	logger.add(
		"logs/errors.log",
		level="ERROR",
		rotation="5 MB"
	)

	log = logger
except Exception:
	# Fallback simple logger when loguru is not installed
	import logging
	import sys

	logging.basicConfig(level=logging.INFO, stream=sys.stdout)
	log = logging.getLogger("job-agent-ai")