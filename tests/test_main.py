import os
import sys
import unittest
from unittest.mock import patch

# Ensure project root is on sys.path so `import app.main` works when tests are
# run directly or via unittest discovery from different CWDs.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import app.main as main_mod

class TestMain(unittest.TestCase):
    def test_start_runs_without_error(self):
        """start() should run without raising an exception."""
        try:
            main_mod.start()
        except Exception as exc:
            self.fail(f"start() raised an exception: {exc}")

    @patch("app.main.log")
    def test_start_logs_info(self, mock_log):
        """start() should log the expected startup messages."""
        main_mod.start()
        calls = [str(c) for c in mock_log.info.call_args_list]
        self.assertTrue(
            any("Job Agent Started" in c for c in calls),
            f"Expected 'Job Agent Started' in log calls: {calls}"
        )

    @patch("app.agents.apply_engine.run_agent")
    def test_main_with_run_flag(self, mock_run_agent):
        """main() with --run should invoke the agent pipeline."""
        mock_run_agent.return_value = {
            "matched_jobs": [{"title": "Test"}],
            "applications_submitted": 1,
        }
        with patch("sys.argv", ["main.py", "--run"]):
            main_mod.main()
        mock_run_agent.assert_called_once()

if __name__ == '__main__':
    unittest.main()
