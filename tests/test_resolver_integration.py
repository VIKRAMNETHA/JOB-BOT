import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestResolverIntegration(unittest.TestCase):
    def test_imports(self):
        # Import modules to catch syntax/runtime import errors
        import importlib
        importlib.import_module('app.agents.linkedin.apply_jobs')
        importlib.import_module('app.agents.naukri.apply_jobs')
        importlib.import_module('app.services.question_resolver')


if __name__ == '__main__':
    unittest.main()
