#!/usr/bin/env bash
# Start the Job Agent AI application
set -e
PYTHON_EXEC="${PYTHON_EXEC:-python3}"
echo "Starting Job Agent AI..."
"${PYTHON_EXEC}" "${PWD}/app/main.py"
