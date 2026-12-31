"""Local salted-hash teacher PIN gate for approving or editing library lessons.

Security guarantees:
- Stores ONLY a random 16-byte salt + PBKDF2-HMAC-SHA256 hash in `generated/teacher_pin.json`
  (explicitly gitignored — never committed).
- Constant-time verification via `hmac.compare_digest`.
- Rate-limits repeated failed attempts (5 failures -> 5-minute lockout), persisted across restarts.
- Never logs, returns, or persists plaintext PIN values.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from config import GENERATED_DIR

PIN_FILE = GENERATED_DIR / "teacher_pin.json"
PBKDF2_ITERATIONS = 240_000
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 300

_LOCK = threading.Lock()


class TeacherPinError(ValueError):
    """Base error for teacher PIN checks."""


class PinNotConfiguredError(TeacherPinError):
    """Raised when approve/edit is attempted before a local teacher PIN is set."""


class PinInvalidError(TeacherPinError):
    """Raised when a supplied PIN is missing or does not match."""


class PinLockedError(TeacherPinError):
    """Raised after repeated failed attempts trigger a temporary lockout."""

    def __init__(self, message: str, retry_after_seconds: int) -> None:
        super().__init__(message)
        self.retry_after_seconds = max(1, int(retry_after_seconds))


def _pin_path() -> Path:
    return PIN_FILE


def _read_state() -> dict[str, Any] | None:
    p = _pin_path()
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _write_state(state: dict[str, Any]) -> None:
    p = _pin_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _derive_hash(pin: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iterations)


def _validate_pin_format(pin: str) -> str:
    s = (pin or "").strip()
    if len(s) < 4 or len(s) > 32:
        raise TeacherPinError("Teacher PIN must be 4 to 32 characters long.")
    if any(ch.isspace() for ch in s):
        raise TeacherPinError("Teacher PIN must not contain spaces.")
    return s


def get_pin_status() -> dict[str, Any]:
    with _LOCK:
        state = _read_state()
        if not state or not state.get("hash") or not state.get("salt"):
            return {"pin_configured": False, "locked": False, "retry_after_seconds": 0, "attempts_remaining": MAX_FAILED_ATTEMPTS}
        now = time.time()
        locked_until = float(state.get("locked_until") or 0.0)
        if locked_until > now:
            return {
                "pin_configured": True,
                "locked": True,
                "retry_after_seconds": int(locked_until - now + 0.999),
                "attempts_remaining": 0,
            }
        failed = int(state.get("failed_attempts") or 0)
        return {
            "pin_configured": True,
            "locked": False,
            "retry_after_seconds": 0,
            "attempts_remaining": max(0, MAX_FAILED_ATTEMPTS - failed),
        }


def _verify_locked(pin: str | None) -> dict[str, Any]:
    """Caller must hold `_LOCK`."""
    state = _read_state()
    if not state or not state.get("hash") or not state.get("salt"):
        raise PinNotConfiguredError("No local teacher PIN is set yet. Set a teacher PIN before approving or editing lessons.")

    now = time.time()
    locked_until = float(state.get("locked_until") or 0.0)
    if locked_until > now:
        wait = int(locked_until - now + 0.999)
        raise PinLockedError(f"Too many wrong PIN attempts. Try again in {wait} seconds.", wait)

    if not pin or not isinstance(pin, str) or not pin.strip():
        raise PinInvalidError("Teacher PIN is required for this action.")

    candidate = pin.strip()
    try:
        salt = base64.b64decode(str(state["salt"]))
        expected = base64.b64decode(str(state["hash"]))
        iterations = int(state.get("iterations") or PBKDF2_ITERATIONS)
    except Exception:
        raise PinNotConfiguredError("Stored teacher PIN state is invalid. Reset the local PIN file.")

    actual = _derive_hash(candidate, salt, iterations)
    if hmac.compare_digest(actual, expected):
        if state.get("failed_attempts") or state.get("locked_until"):
            state["failed_attempts"] = 0
            state["locked_until"] = 0.0
            _write_state(state)
        return state

    failed = int(state.get("failed_attempts") or 0) + 1
    state["failed_attempts"] = failed
    if failed >= MAX_FAILED_ATTEMPTS:
        state["locked_until"] = now + LOCKOUT_SECONDS
        state["failed_attempts"] = 0
        _write_state(state)
        raise PinLockedError(
            f"Too many wrong PIN attempts. Locked for {LOCKOUT_SECONDS // 60} minutes.",
            LOCKOUT_SECONDS,
        )
    _write_state(state)
    left = MAX_FAILED_ATTEMPTS - failed
    raise PinInvalidError(f"Incorrect teacher PIN. {left} attempt(s) remaining before temporary lockout.")


def verify_teacher_pin(pin: str | None) -> bool:
    """Verify the supplied teacher PIN, enforcing rate-limit lockout."""
    with _LOCK:
        _verify_locked(pin)
        return True


def set_teacher_pin(new_pin: str, current_pin: str | None = None) -> dict[str, Any]:
    """Set the local teacher PIN (first time) or change it (requires valid current_pin)."""
    clean_new = _validate_pin_format(new_pin)
    with _LOCK:
        existing = _read_state()
        if existing and existing.get("hash") and existing.get("salt"):
            _verify_locked(current_pin)

        salt = secrets.token_bytes(16)
        digest = _derive_hash(clean_new, salt, PBKDF2_ITERATIONS)
        state = {
            "algorithm": "pbkdf2_hmac_sha256",
            "iterations": PBKDF2_ITERATIONS,
            "salt": base64.b64encode(salt).decode("ascii"),
            "hash": base64.b64encode(digest).decode("ascii"),
            "failed_attempts": 0,
            "locked_until": 0.0,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }
        _write_state(state)
    return get_pin_status()
