"""Tests for Naukri agent modules."""

import unittest
from unittest.mock import patch, MagicMock
from app.agents.naukri.login import login as naukri_login

class TestNaukriLogin(unittest.TestCase):
    @patch("app.agents.naukri.login.sync_playwright")
    def test_login_with_valid_credentials(self, mock_playwright):
        mock_p = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_page = MagicMock()

        mock_playwright.return_value.__enter__ = MagicMock(return_value=mock_p)
        mock_p.chromium.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page

        with patch("app.agents.naukri.login.settings.NAUKRI_EMAIL", "test@example.com"):
            with patch("app.agents.naukri.login.settings.NAUKRI_PASSWORD", "password"):
                result = naukri_login()

        self.assertTrue(result)
        mock_page.goto.assert_called_with("https://www.naukri.com/nlogin/login")

if __name__ == "__main__":
    unittest.main()