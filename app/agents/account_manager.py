"""Account Manager — detects login/registration pages, creates accounts, and reuses credentials.

Stores credentials in a local JSON file (NOT secure — user should eventually
migrate to keyring or OS keychain for production).
"""

import json
import secrets
import string
from pathlib import Path
from typing import Dict, Any, Optional
from app.utils.logger import log

CREDENTIALS_FILE = Path("storage/credentials.json")


def _ensure_storage():
    CREDENTIALS_FILE.parent.mkdir(parents=True, exist_ok=True)


def _load_credentials() -> Dict[str, Any]:
    _ensure_storage()
    if not CREDENTIALS_FILE.exists():
        return {}
    try:
        return json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        log.warning(f"[ACCOUNT] Could not load credentials: {exc}")
        return {}


def _save_credentials(data: Dict[str, Any]):
    _ensure_storage()
    try:
        CREDENTIALS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        log.error(f"[ACCOUNT] Could not save credentials: {exc}")


# ── Detection ────────────────────────────────────────────────────────────────

def detect_login_page(page) -> bool:
    """Heuristics to detect if current page is a login page."""
    try:
        # Check URL
        url = page.url.lower()
        login_keywords = ["login", "signin", "sign-in", "auth", "authenticate", "sso"]
        url_has_login = any(kw in url for kw in login_keywords)

        # Check for password input
        has_password = page.locator('input[type="password"]').count() > 0

        # Check for login button text
        login_btn_texts = ["log in", "login", "sign in", "signin", "continue with email"]
        has_login_btn = any(
            page.locator(f"button:has-text('{t}')").count() > 0
            for t in login_btn_texts
        )

        return has_password and (url_has_login or has_login_btn)
    except Exception:
        return False


def detect_registration_page(page) -> bool:
    """Heuristics to detect if current page is a registration / sign-up page."""
    try:
        url = page.url.lower()
        reg_keywords = ["register", "signup", "sign-up", "create account", "join", "apply"]
        url_has_reg = any(kw in url for kw in reg_keywords)

        # Password + confirm password is strong signal
        password_inputs = page.locator('input[type="password"]').count()
        has_password = password_inputs >= 1

        # Check for sign-up button text
        signup_texts = ["sign up", "signup", "create account", "register", "join now", "get started"]
        has_signup_btn = any(
            page.locator(f"button:has-text('{t}')").count() > 0
            for t in signup_texts
        )

        # Also look for email input without typical login-only markers
        has_email = page.locator('input[type="email"]').count() > 0

        return has_password and has_email and (url_has_reg or has_signup_btn or password_inputs >= 2)
    except Exception:
        return False


# ── Credential storage ─────────────────────────────────────────────────────

def store_credentials(platform: str, email: str, password: str, extra: Dict[str, Any] = None):
    """Store credentials for a platform."""
    data = _load_credentials()
    data[platform] = {
        "email": email,
        "password": password,
        "extra": extra or {},
    }
    _save_credentials(data)
    log.info(f"[ACCOUNT] Credentials stored for {platform}")


def get_credentials(platform: str) -> Optional[Dict[str, str]]:
    """Retrieve stored credentials for a platform."""
    data = _load_credentials()
    creds = data.get(platform)
    if creds:
        return {
            "email": creds.get("email", ""),
            "password": creds.get("password", ""),
        }
    return None


def has_credentials(platform: str) -> bool:
    """Check if we have stored credentials for a platform."""
    return get_credentials(platform) is not None


# ── Login / Registration ─────────────────────────────────────────────────────

def generate_password(length: int = 16) -> str:
    """Generate a random secure password."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def login(page, platform: str, email: str = None, password: str = None) -> bool:
    """Attempt to log in using stored or provided credentials.

    Returns True if login appears successful.
    """
    if not email or not password:
        creds = get_credentials(platform)
        if not creds:
            log.warning(f"[ACCOUNT] No credentials for {platform}")
            return False
        email = creds["email"]
        password = creds["password"]

    log.info(f"[ACCOUNT] Logging in to {platform} as {email}")
    try:
        # Fill email
        email_input = page.locator('input[type="email"], input[name*="email"], input[id*="email"]').first
        if email_input.count():
            email_input.fill(email)
        else:
            # Try username input
            user_input = page.locator('input[type="text"]').first
            if user_input.count():
                user_input.fill(email)

        # Fill password
        pwd_input = page.locator('input[type="password"]').first
        if pwd_input.count():
            pwd_input.fill(password)

        # Click login button
        for btn_text in ["log in", "login", "sign in", "continue", "next"]:
            btn = page.locator(f"button:has-text('{btn_text}')").first
            if btn.count() and btn.is_visible():
                btn.click()
                page.wait_for_timeout(3000)
                break

        # Check for error messages
        errors = page.locator("[class*='error'], [class*='alert'], .form-error").all()
        for err in errors:
            if err.is_visible():
                text = err.inner_text().strip()
                if text and len(text) < 200:
                    log.warning(f"[ACCOUNT] Login error: {text}")
                    return False

        # Check if still on login page
        if not detect_login_page(page):
            log.info(f"[ACCOUNT] Login to {platform} appears successful")
            return True
        else:
            log.warning(f"[ACCOUNT] Still on login page after attempt")
            return False

    except Exception as exc:
        log.error(f"[ACCOUNT] Login failed: {exc}")
    return False


def create_account(page, platform: str, profile: Dict[str, Any]) -> bool:
    """Fill registration form and create an account.

    Uses profile email; generates a password if none stored.
    Stores credentials after successful creation.
    """
    email = profile.get("email", "")
    if not email:
        log.error("[ACCOUNT] Cannot create account: no email in profile")
        return False

    # Check if we already have credentials
    if has_credentials(platform):
        log.info(f"[ACCOUNT] Credentials already exist for {platform}")
        return False

    password = generate_password()
    log.info(f"[ACCOUNT] Creating account on {platform} for {email}")

    try:
        from app.agents.form_engine import fill_form

        # Fill the registration form
        filled = fill_form(page, profile, skip_unknown=False)
        log.info(f"[ACCOUNT] Filled registration fields: {filled}")

        # Ensure password is set
        pwd_inputs = page.locator('input[type="password"]').all()
        if len(pwd_inputs) >= 1:
            pwd_inputs[0].fill(password)
        if len(pwd_inputs) >= 2:
            # Confirm password
            pwd_inputs[1].fill(password)

        # Click submit / create account
        for btn_text in ["create account", "sign up", "register", "join", "submit", "continue"]:
            btn = page.locator(f"button:has-text('{btn_text}')").first
            if btn.count() and btn.is_visible():
                btn.click()
                page.wait_for_timeout(3000)
                break

        # Check for errors
        errors = page.locator("[class*='error'], [class*='alert']").all()
        for err in errors:
            if err.is_visible():
                text = err.inner_text().strip()
                if text and len(text) < 200:
                    log.warning(f"[ACCOUNT] Registration error: {text}")
                    return False

        # Store credentials
        store_credentials(platform, email, password)
        log.info(f"[ACCOUNT] Account created and credentials stored for {platform}")
        return True

    except Exception as exc:
        log.error(f"[ACCOUNT] Account creation failed: {exc}")
    return False


def ensure_authenticated(page, platform: str, profile: Dict[str, Any]) -> bool:
    """Ensure the page is authenticated for the given platform.

    If login page detected → tries stored credentials.
    If registration page detected → creates account.
    Returns True if authenticated (or no auth needed).
    """
    if not detect_login_page(page) and not detect_registration_page(page):
        return True  # No auth needed or already logged in

    if detect_login_page(page):
        if has_credentials(platform):
            return login(page, platform)
        else:
            log.warning(f"[ACCOUNT] Login required for {platform} but no credentials stored")
            return False

    if detect_registration_page(page):
        return create_account(page, platform, profile)

    return False
