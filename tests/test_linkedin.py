"""Tests for LinkedIn agent modules."""

import unittest
from unittest.mock import patch, MagicMock
from app.agents.linkedin.login import LinkedInLogin

class TestLinkedInLogin(unittest.TestCase):
    @patch("app.agents.linkedin.login.sync_playwright")
    def test_login_with_valid_credentials(self, mock_playwright):
        mock_p = MagicMock()
        mock_browser = MagicMock()
        mock_context = MagicMock()
        mock_page = MagicMock()
        mock_page.url = "https://www.linkedin.com/feed/"

        mock_playwright.return_value.__enter__ = MagicMock(return_value=mock_p)
        mock_p.chromium.launch.return_value = mock_browser
        mock_browser.new_context.return_value = mock_context
        mock_context.new_page.return_value = mock_page

        with patch("app.agents.linkedin.login.settings.LINKEDIN_EMAIL", "test@example.com"):
            with patch("app.agents.linkedin.login.settings.LINKEDIN_PASSWORD", "password"):
                with patch("app.agents.linkedin.login.Path.exists", return_value=False):
                    login = LinkedInLogin()
                    result = login.login()

        mock_page.goto.assert_called_with(
            "https://www.linkedin.com/login",
            wait_until="load",
            timeout=60000,
        )
        self.assertTrue(result)

if __name__ == "__main__":
    unittest.main()