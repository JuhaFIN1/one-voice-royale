"""Shared constants + app-secret resolution for the auth.selaa.fi integration."""

from __future__ import annotations

BLUEXDEV_BASE_URL = "https://auth.selaa.fi"
BLUEXDEV_APP_SLUG = "one-voice-royale"
SSO_CALLBACK_PORT = 53991


def resolve_app_credentials(secure_store_path: str) -> tuple[str, str]:
    """Returns (api_key, app_secret).

    First call after install seeds the DPAPI-encrypted store at
    secure_store_path from bluexdev_secrets.py, then every call (including
    this first one) treats that encrypted store as authoritative — no
    plaintext copy is read again once it exists.
    """
    from bluexdev_dpapi import load_encrypted_json, save_encrypted_json

    cached = load_encrypted_json(secure_store_path)
    if cached and cached.get("api_key") and cached.get("app_secret"):
        return cached["api_key"], cached["app_secret"]

    try:
        from bluexdev_secrets import BLUEXDEV_API_KEY, BLUEXDEV_APP_SECRET
    except ImportError:
        return "", ""

    try:
        save_encrypted_json(secure_store_path, {
            "api_key": BLUEXDEV_API_KEY, "app_secret": BLUEXDEV_APP_SECRET,
        })
    except Exception:
        pass
    return BLUEXDEV_API_KEY, BLUEXDEV_APP_SECRET
