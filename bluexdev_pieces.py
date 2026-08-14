"""
Piece-sync (GET /api/v1/agent/pieces, POST /api/v1/agent/pieces/{slug}/ack) —
X-API-Key. Not part of the vendored bluexdev_agent.py because the upstream
SDK (D:\\BluexDEV\\auth-selaa-fi\\sdk\\python\\bluexdev_agent.py) doesn't have
it yet either (verified 2026-08-14) — kept as its own small module instead of
hand-editing the vendored file, which explicitly asks not to be hand-edited.

Lets this app track which version of a shared, multi-project code fragment
("piece" — e.g. bluexdev_agent.py itself, tracked server-side as the
"bluexdev-agent-sdk" piece) it has integrated, purely for the developer's own
cross-project rollout visibility in the admin panel. No behavior in this app
depends on the result.
"""

from __future__ import annotations

import requests

from bluexdev_config import BLUEXDEV_BASE_URL

_TIMEOUT = 15


def get_pieces(api_key: str, base_url: str = BLUEXDEV_BASE_URL) -> list[dict]:
    resp = requests.get(
        f"{base_url.rstrip('/')}/api/v1/agent/pieces",
        headers={"X-API-Key": api_key}, timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json().get("pieces", [])


def ack_piece(api_key: str, slug: str, new_version: str | None = None,
              content_hash: str | None = None, base_url: str = BLUEXDEV_BASE_URL) -> dict:
    body = {}
    if new_version:
        body["new_version"] = new_version
    if content_hash:
        body["content_hash"] = content_hash
    resp = requests.post(
        f"{base_url.rstrip('/')}/api/v1/agent/pieces/{slug}/ack",
        json=body, headers={"X-API-Key": api_key}, timeout=_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()
