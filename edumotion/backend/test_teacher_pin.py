"""Tests for local salted-hash teacher PIN gate & rate-limiting."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import teacher_auth as ta


def test_salted_hash_never_stores_plaintext() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        orig = ta.PIN_FILE
        ta.PIN_FILE = Path(tmp) / "teacher_pin.json"
        try:
            assert ta.get_pin_status()["pin_configured"] is False
            try:
                ta.verify_teacher_pin("1234")
                raise AssertionError("Expected PinNotConfiguredError")
            except ta.PinNotConfiguredError:
                pass

            ta.set_teacher_pin("4826")
            raw = ta.PIN_FILE.read_text(encoding="utf-8")
            assert "4826" not in raw, "Plaintext PIN must never be stored"
            data1 = json.loads(raw)
            assert data1["algorithm"] == "pbkdf2_hmac_sha256"
            assert data1["salt"] and data1["hash"]

            assert ta.verify_teacher_pin("4826") is True

            # Changing PIN requires current PIN and produces a NEW random salt + hash
            try:
                ta.set_teacher_pin("9999", current_pin="0000")
                raise AssertionError("Expected PinInvalidError when changing without current PIN")
            except ta.PinInvalidError:
                pass

            ta.set_teacher_pin("9999", current_pin="4826")
            data2 = json.loads(ta.PIN_FILE.read_text(encoding="utf-8"))
            assert "9999" not in json.dumps(data2)
            assert data2["salt"] != data1["salt"], "Expected fresh random salt on PIN change"
            assert ta.verify_teacher_pin("9999") is True
        finally:
            ta.PIN_FILE = orig
    print("PASS: test_salted_hash_never_stores_plaintext")


def test_rate_limit_lockout_after_repeated_failures() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        orig = ta.PIN_FILE
        ta.PIN_FILE = Path(tmp) / "teacher_pin.json"
        try:
            ta.set_teacher_pin("7319")
            for attempt in range(ta.MAX_FAILED_ATTEMPTS - 1):
                try:
                    ta.verify_teacher_pin("0000")
                    raise AssertionError(f"Attempt {attempt + 1} should fail")
                except ta.PinInvalidError:
                    pass

            # Final allowed failure triggers lockout
            try:
                ta.verify_teacher_pin("0000")
                raise AssertionError("Expected PinLockedError on max failures")
            except ta.PinLockedError as exc:
                assert exc.retry_after_seconds > 0

            # Even the CORRECT PIN must be rejected during lockout
            try:
                ta.verify_teacher_pin("7319")
                raise AssertionError("Expected PinLockedError even for correct PIN while locked")
            except ta.PinLockedError:
                pass

            st = ta.get_pin_status()
            assert st["locked"] is True and st["retry_after_seconds"] > 0
        finally:
            ta.PIN_FILE = orig
    print("PASS: test_rate_limit_lockout_after_repeated_failures")


def test_pin_file_is_gitignored() -> None:
    root = Path(__file__).resolve().parents[2]
    res = subprocess.run(
        ["git", "check-ignore", "-q", "generated/teacher_pin.json"],
        cwd=str(root),
        check=False,
    )
    assert res.returncode == 0, "generated/teacher_pin.json must be gitignored"
    print("PASS: test_pin_file_is_gitignored")


if __name__ == "__main__":
    test_salted_hash_never_stores_plaintext()
    test_rate_limit_lockout_after_repeated_failures()
    test_pin_file_is_gitignored()
    print("ALL TEACHER PIN TESTS PASSED")
