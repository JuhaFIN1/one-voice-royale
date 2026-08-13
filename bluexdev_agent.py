"""
BluexDev Auth & Control Agent — Python client (Linux / macOS / Windows, cross-platform)

Vendored from D:\\BluexDEV\\auth-selaa-fi\\sdk\\python\\bluexdev_agent.py (unmodified) —
do not hand-edit; re-copy from the source SDK if it changes.

Requires: requests  (already a dependency of ai_voice_app.py)

Usage:
    from bluexdev_agent import BluexDevAgent

    agent = BluexDevAgent("YOUR_API_KEY")
    agent.heartbeat("1.2.0", {"cpu": 12.5, "memory_mb": 256})
    if agent.is_enabled("new_checkout"):
        ...
    agent.log("error", "Payment failed", {"order_id": 123})
    lic = agent.verify_license("XXXX-XXXX-XXXX-XXXX")
"""

from __future__ import annotations

import time
from typing import Any, Callable, Iterable

import requests


class BluexDevAgent:
    def __init__(self, api_key: str, base_url: str = "https://auth.selaa.fi",
                 timeout: int = 15, cache_ttl: int = 300) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.cache_ttl = cache_ttl
        self._cache: dict[str, tuple[float, Any]] = {}
        self._session = requests.Session()
        self._session.headers.update({
            "X-API-Key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        })

    # ── Heartbeat ─────────────────────────────────────────────────────────
    def heartbeat(self, version: str = "1.0.0", metrics: dict | None = None) -> dict:
        payload = {"agent_version": version, **(metrics or {})}
        return self._post("/api/v1/agent/heartbeat", payload)

    # ── Feature flags ─────────────────────────────────────────────────────
    def get_flags(self) -> dict[str, bool]:
        data = self._get("/api/v1/flags", cache=True)
        return data.get("flags", {})

    def is_enabled(self, flag_key: str, default: bool = False) -> bool:
        return self.get_flags().get(flag_key, default)

    # ── Config ────────────────────────────────────────────────────────────
    def get_config(self, env: str = "production") -> dict[str, str]:
        data = self._get(f"/api/v1/config?env={env}", cache=True)
        return data.get("config", {})

    def config(self, key: str, default: Any = None, env: str = "production") -> Any:
        return self.get_config(env).get(key, default)

    # ── License ───────────────────────────────────────────────────────────
    def verify_license(self, license_key: str) -> dict:
        return self._post("/api/v1/license/verify", {"license_key": license_key})

    # ── Version check ─────────────────────────────────────────────────────
    def check_version(self, current: str) -> dict:
        return self._get(f"/api/v1/version/check?current={current}")

    # ── Notifications & changelog ─────────────────────────────────────────
    def get_notifications(self) -> list:
        return self._get("/api/v1/notifications", cache=True).get("notifications", [])

    def get_changelog(self, limit: int = 10) -> list:
        return self._get(f"/api/v1/changelog?limit={limit}", cache=True).get("entries", [])

    # Uutta auth.selaa.fi:llä -tiedotteet. Julkaisu lähtee lisäksi aina myös suoraan Telegramiin
    # kehittäjälle jos yhteys on linkitetty, riippumatta kutsutko tätä.
    def get_platform_announcements(self, limit: int = 50) -> list:
        return self._get(f"/api/v1/platform-announcements?limit={limit}", cache=True).get("announcements", [])

    # ── Logging ───────────────────────────────────────────────────────────
    def log(self, level: str, message: str, context: dict | None = None) -> None:
        # level: debug|info|warning|error|critical
        self._post("/api/v1/logs", {"level": level, "message": message, "context": context or {}})

    def log_batch(self, entries: Iterable[dict]) -> None:
        entries = list(entries)
        if entries:
            self._post("/api/v1/logs/batch", {"logs": entries})

    # ── Remote commands (pull model) ──────────────────────────────────────
    def get_commands(self) -> list:
        return self._get("/api/v1/agent/commands").get("commands", [])

    def complete_command(self, command_id: int, status: str, result: str = "", error: str = "") -> None:
        self._post(f"/api/v1/agent/commands/{command_id}/result",
                   {"status": status, "result": result, "error": error})

    # ── Convenience: heartbeat + process pending commands ─────────────────
    def cycle(self, version: str, metrics: dict, handler: Callable[[dict], dict]) -> None:
        hb = self.heartbeat(version, metrics)
        if hb.get("pending_commands"):
            for cmd in self.get_commands():
                try:
                    r = handler(cmd)
                    self.complete_command(int(cmd["id"]), r.get("status", "success"),
                                          r.get("result", ""), r.get("error", ""))
                except Exception as e:  # noqa: BLE001
                    self.complete_command(int(cmd["id"]), "failure", "", str(e))

    # ── Internal HTTP ─────────────────────────────────────────────────────
    def _get(self, path: str, cache: bool = False) -> dict:
        key = "GET:" + path
        if cache and key in self._cache:
            ts, body = self._cache[key]
            if time.time() - ts < self.cache_ttl:
                return body
        resp = self._session.get(self.base_url + path, timeout=self.timeout)
        body = resp.json() if resp.text else {}
        if cache and resp.ok:
            self._cache[key] = (time.time(), body)
        return body

    def _post(self, path: str, data: dict) -> dict:
        resp = self._session.post(self.base_url + path, json=data, timeout=self.timeout)
        return resp.json() if resp.text else {}
