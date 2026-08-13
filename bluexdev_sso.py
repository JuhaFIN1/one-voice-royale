"""
SSO login against auth.selaa.fi for One Voice Royale.

Contract verified directly against auth-selaa-fi's own PHP source
(src/Controllers/SSOController.php) AND live curl against production, not
just the SDK README / prior integration notes — both of those turned out to
be wrong on one point: /api/v1/sso/exchange also requires an X-API-Key
header (src/Routes/api.php wires AppMiddleware onto that route, verified by
a bogus-token curl going 401 "Unauthorized" without the header and 401
"Invalid or expired SSO token" — the real, expected error — with it).
The exchange body itself is {"token","app_secret"}, NOT {"token","state"}
as the SDK README claims; state is a local CSRF check against the
/callback redirect only, done here before ever calling exchange.

The local callback listener MUST accept connections in a loop, not just
once. A single-accept listener is a real bug (found and fixed in the
sibling one-dj project): a stray local process/security software probing
the port burns the one-shot accept slot before the real browser redirect
arrives, and the real login then fails with a connection error. Here,
http.server.HTTPServer.handle_request() is called repeatedly in a loop
until either a valid callback is received or the overall timeout expires,
so one bad/silent connection can never wedge the whole login attempt.
"""

from __future__ import annotations

import http.server
import json
import os
import queue
import secrets
import threading
import time
import webbrowser
from urllib.parse import parse_qs, urlparse

import requests

from bluexdev_config import BLUEXDEV_APP_SLUG, BLUEXDEV_BASE_URL, SSO_CALLBACK_PORT

# How long a single accepted-but-silent connection may block the listener
# before it's abandoned and the loop moves on to the next one.
_PER_CONNECTION_TIMEOUT = 5
# How long the whole login attempt (opening the browser, user logging in,
# redirect landing back) is allowed to take before giving up.
_OVERALL_TIMEOUT = 180


class SsoLoginFlow:
    def __init__(self, api_key: str, app_secret: str, base_url: str = BLUEXDEV_BASE_URL,
                 app_slug: str = BLUEXDEV_APP_SLUG, port: int = SSO_CALLBACK_PORT):
        self._api_key = api_key
        self._app_secret = app_secret
        self._base_url = base_url.rstrip("/")
        self._app_slug = app_slug
        self._port = port
        self._server = None

    def login(self, result_queue: "queue.Queue") -> None:
        """Starts the login attempt in a background thread. Puts exactly one
        ("ok", session_dict) or ("error", message) tuple onto result_queue
        when done. Caller must drain result_queue on the Qt main thread via
        a polling QTimer — do not call Qt widget methods from this thread.
        """
        threading.Thread(target=self._run, args=(result_queue,), daemon=True).start()

    def cancel(self) -> None:
        if self._server is not None:
            try:
                self._server.server_close()
            except Exception:
                pass

    def _run(self, result_queue: "queue.Queue") -> None:
        expected_state = secrets.token_hex(16)
        outcome: dict = {}
        done = threading.Event()
        api_key = self._api_key
        app_secret = self._app_secret
        base_url = self._base_url

        class _Handler(http.server.BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.request.settimeout(_PER_CONNECTION_TIMEOUT)

            def log_message(self, *args):
                pass

            def do_GET(self):
                parsed = urlparse(self.path)
                if parsed.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return  # keep listening — not our request

                q = parse_qs(parsed.query)
                token = (q.get("token") or [None])[0]
                state = (q.get("state") or [None])[0]

                if not token or not state or state != expected_state:
                    self.send_response(400)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write("<h2>Virheellinen kirjautumispyynto.</h2>".encode("utf-8"))
                    return  # keep listening — could be a stray/forged probe, not the real redirect

                try:
                    resp = requests.post(
                        f"{base_url}/api/v1/sso/exchange",
                        json={"token": token, "app_secret": app_secret},
                        headers={"X-API-Key": api_key},
                        timeout=15,
                    )
                    data = resp.json() if resp.ok else None
                except Exception as e:
                    data = None
                    outcome["error"] = str(e)

                self.send_response(200 if data else 400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                if data and data.get("access_token"):
                    self.wfile.write(
                        "<h2>Kirjautuminen onnistui. Voit sulkea taman ikkunan.</h2>".encode("utf-8"))
                    outcome["session"] = data
                else:
                    self.wfile.write(
                        "<h2>Kirjautuminen epaonnistui. Voit sulkea taman ikkunan.</h2>".encode("utf-8"))
                    outcome.setdefault("error", "exchange_failed")
                done.set()

        try:
            self._server = http.server.HTTPServer(("127.0.0.1", self._port), _Handler)
        except OSError as e:
            result_queue.put(("error", f"Paikallista kuuntelijaa ei voitu avata porttiin {self._port}: {e}"))
            return

        self._server.timeout = _PER_CONNECTION_TIMEOUT
        redirect = f"http://127.0.0.1:{self._port}/callback"
        url = f"{base_url}/sso/init?app={self._app_slug}&redirect={redirect}&state={expected_state}"
        webbrowser.open(url)

        deadline = time.time() + _OVERALL_TIMEOUT
        try:
            while not done.is_set() and time.time() < deadline:
                self._server.handle_request()
        finally:
            try:
                self._server.server_close()
            except Exception:
                pass
            self._server = None

        if done.is_set() and outcome.get("session"):
            result_queue.put(("ok", outcome["session"]))
        elif done.is_set():
            result_queue.put(("error", outcome.get("error", "exchange_failed")))
        else:
            result_queue.put(("error", "timeout"))


def save_session(path: str, session: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(session, f, ensure_ascii=False, indent=2)


def load_session(path: str) -> dict | None:
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return None


def clear_session(path: str) -> None:
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass
