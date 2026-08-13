"""
Windows DPAPI (CryptProtectData/CryptUnprotectData) wrapper via ctypes — no
extra pip dependency (avoids pywin32 just for this).

Used to keep the BluexDev app-level X-API-Key/app_secret off disk in
plaintext once %APPDATA% has a copy. Current-user scope: the encrypted blob
only decrypts under the same Windows user account that created it, so a
backup/sync/copy of the file to another machine or account is useless
without also compromising that account's own credentials.

Not a general-purpose module: only handles the one app-secret bundle this
project needs, stored as a single encrypted JSON blob.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import sys


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _to_blob(data: bytes) -> _DATA_BLOB:
    buf = ctypes.create_string_buffer(data, len(data))
    return _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _from_blob(blob: _DATA_BLOB) -> bytes:
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob.pbData)


def _protect(data: bytes) -> bytes:
    in_blob = _to_blob(data)
    out_blob = _DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
    )
    if not ok:
        raise ctypes.WinError()
    return _from_blob(out_blob)


def _unprotect(data: bytes) -> bytes:
    in_blob = _to_blob(data)
    out_blob = _DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
    )
    if not ok:
        raise ctypes.WinError()
    return _from_blob(out_blob)


def save_encrypted_json(path: str, data: dict) -> None:
    if sys.platform != "win32":
        return
    raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
    enc = _protect(raw)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(enc)


def load_encrypted_json(path: str) -> dict | None:
    if sys.platform != "win32" or not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            enc = f.read()
        raw = _unprotect(enc)
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None
