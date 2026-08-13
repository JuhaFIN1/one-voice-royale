"""
Server-authoritative trial/license status for One Voice Royale.

Never computed locally. Every access decision is based on the freshest
GET /api/v1/license/status response from THIS startup — no fallback to a
locally cached day-count, ever. Any failure (offline, server down, expired/
invalid token) is treated as access denied (fail-closed), matching the
same model already shipped in the sibling one-dj project.

Both endpoints use the SSO access_token as "Authorization: Bearer <token>",
never X-API-Key — trial/license state is tied to the logged-in person, not
the application.
"""

from __future__ import annotations

import requests

from bluexdev_config import BLUEXDEV_APP_SLUG, BLUEXDEV_BASE_URL

_TIMEOUT = 15


class AccessStatus:
    def __init__(self, allowed: bool, status: str, days_remaining: int | None,
                 expires_at: str | None, error: str | None = None):
        self.allowed = allowed
        self.status = status  # "trial" | "licensed" | "expired" | "none" | "error"
        self.days_remaining = days_remaining
        self.expires_at = expires_at
        self.error = error


def _headers(access_token: str) -> dict:
    return {"Authorization": f"Bearer {access_token}"}


def start_trial(access_token: str, base_url: str = BLUEXDEV_BASE_URL,
                 app_slug: str = BLUEXDEV_APP_SLUG) -> dict | None:
    try:
        resp = requests.post(
            f"{base_url.rstrip('/')}/api/v1/license/trial/start",
            json={"app": app_slug}, headers=_headers(access_token), timeout=_TIMEOUT,
        )
        if resp.ok:
            return resp.json()
        return None  # e.g. 409 "trial already used" — not an error, just no new trial
    except Exception:
        return None


def get_access_status(access_token: str, base_url: str = BLUEXDEV_BASE_URL,
                       app_slug: str = BLUEXDEV_APP_SLUG) -> AccessStatus:
    try:
        resp = requests.get(
            f"{base_url.rstrip('/')}/api/v1/license/status?app={app_slug}",
            headers=_headers(access_token), timeout=_TIMEOUT,
        )
        if not resp.ok:
            return AccessStatus(False, "error", None, None, f"HTTP {resp.status_code}")
        data = resp.json()
        status = data.get("status", "none")
        allowed = status in ("trial", "licensed")
        return AccessStatus(allowed, status, data.get("days_remaining"), data.get("expires_at"))
    except Exception as e:
        return AccessStatus(False, "error", None, None, str(e))


def ensure_access(access_token: str, base_url: str = BLUEXDEV_BASE_URL,
                   app_slug: str = BLUEXDEV_APP_SLUG) -> AccessStatus:
    """Fetch status; if "none" (never started), start a trial once and re-check.
    Still fail-closed throughout — a failed start_trial just falls through to
    the original "none" status result, which is not allowed."""
    status = get_access_status(access_token, base_url, app_slug)
    if status.status == "none":
        if start_trial(access_token, base_url, app_slug) is not None:
            status = get_access_status(access_token, base_url, app_slug)
    return status
