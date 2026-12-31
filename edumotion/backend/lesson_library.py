"""Reviewed & approved lesson library (Phase 5).

Rules:
- Teachers/owners may save, edit, and explicitly approve a lesson.
- Metadata stored: topic, age_group, language, reviewer, approved_at, approved.
- Any edit to a lesson AUTOMATICALLY removes approval (`approved = False`).
- Unapproved lessons are always labeled `approved: False` / `approval_label: "Unapproved draft"`.
- Code NEVER marks a lesson approved automatically.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from config import GENERATED_DIR, safe_child, slugify, validate_job_id

REVIEWED_DIR = GENERATED_DIR / "reviewed_library"


def _entry_id(topic: str, age_group: str, language: str) -> str:
    return f"{slugify(topic, 34)}_{slugify(age_group, 8)}_{slugify(language, 8)}"


def _ensure_dir() -> None:
    REVIEWED_DIR.mkdir(parents=True, exist_ok=True)


def list_library_lessons() -> list[dict[str, Any]]:
    _ensure_dir()
    items: list[dict[str, Any]] = []
    for p in sorted(REVIEWED_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("id"):
                data["approval_label"] = "Teacher approved" if data.get("approved") else "Unapproved draft"
                items.append(data)
        except Exception:
            continue
    return items


def get_library_lesson(entry_id: str) -> dict[str, Any] | None:
    _ensure_dir()
    safe_id = validate_job_id(entry_id)
    p = safe_child(REVIEWED_DIR, f"{safe_id}.json")
    if not p.exists():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    data["approval_label"] = "Teacher approved" if data.get("approved") else "Unapproved draft"
    return data


def find_approved_lesson(topic: str, age_group: str, language: str = "en") -> dict[str, Any] | None:
    """Return an explicitly approved lesson matching topic + age_group + language for instant reuse."""
    eid = _entry_id(topic, age_group, language)
    try:
        found = get_library_lesson(eid)
    except ValueError:
        return None
    if found and found.get("approved") is True:
        return found
    # Also scan normalized topic match in case slug slightly differed
    target_topic = topic.strip().lower()
    for item in list_library_lessons():
        if (
            item.get("approved") is True
            and str(item.get("topic", "")).strip().lower() == target_topic
            and str(item.get("age_group", "")) == age_group
            and str(item.get("language", "en")) == language
        ):
            return item
    return None


def save_library_lesson(
    lesson: dict[str, Any],
    age_group: str,
    language: str = "en",
    entry_id: str | None = None,
) -> dict[str, Any]:
    """Save or update a lesson in the library. ALWAYS resets approval on save/edit."""
    _ensure_dir()
    topic = str(lesson.get("topic") or lesson.get("title") or "").strip()
    if len(topic) < 2:
        raise ValueError("Lesson topic is required.")
    eid = validate_job_id(entry_id) if entry_id else validate_job_id(_entry_id(topic, age_group, language))
    now = datetime.now().isoformat(timespec="seconds")

    existing_created = now
    p = safe_child(REVIEWED_DIR, f"{eid}.json")
    if p.exists():
        try:
            old = json.loads(p.read_text(encoding="utf-8"))
            existing_created = str(old.get("created_at") or now)
        except Exception:
            pass

    record: dict[str, Any] = {
        "id": eid,
        "topic": topic,
        "title": str(lesson.get("title") or topic),
        "age_group": age_group,
        "language": language,
        "approved": False,  # ALWAYS unapproved on create or edit!
        "approval_label": "Unapproved draft",
        "reviewer": None,
        "approved_at": None,
        "created_at": existing_created,
        "updated_at": now,
        "lesson": json.loads(json.dumps(lesson)),
    }
    p.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return record


def edit_library_lesson(entry_id: str, updated_lesson: dict[str, Any]) -> dict[str, Any]:
    """Edit an existing library lesson; automatically strips any previous approval."""
    existing = get_library_lesson(entry_id)
    if not existing:
        raise FileNotFoundError(f"Library lesson '{entry_id}' not found.")
    return save_library_lesson(
        lesson=updated_lesson,
        age_group=str(existing.get("age_group") or "11-15"),
        language=str(existing.get("language") or "en"),
        entry_id=entry_id,
    )


def approve_library_lesson(entry_id: str, reviewer_name: str) -> dict[str, Any]:
    """Explicit human/teacher approval only (never called automatically by AI)."""
    name = (reviewer_name or "").strip()
    if len(name) < 2:
        raise ValueError("Reviewer name is required to approve a lesson.")
    if name.lower() in ("ai", "system", "auto", "ollama", "gemma", "qwen", "bot"):
        raise ValueError("Approval must be performed by a human teacher or owner, not an automated model.")
    existing = get_library_lesson(entry_id)
    if not existing:
        raise FileNotFoundError(f"Library lesson '{entry_id}' not found.")
    now = datetime.now().isoformat(timespec="seconds")
    existing["approved"] = True
    existing["approval_label"] = "Teacher approved"
    existing["reviewer"] = name[:80]
    existing["approved_at"] = now
    existing["updated_at"] = now
    p = safe_child(REVIEWED_DIR, f"{validate_job_id(entry_id)}.json")
    p.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return existing


def revoke_library_approval(entry_id: str) -> dict[str, Any]:
    existing = get_library_lesson(entry_id)
    if not existing:
        raise FileNotFoundError(f"Library lesson '{entry_id}' not found.")
    existing["approved"] = False
    existing["approval_label"] = "Unapproved draft"
    existing["reviewer"] = None
    existing["approved_at"] = None
    existing["updated_at"] = datetime.now().isoformat(timespec="seconds")
    p = safe_child(REVIEWED_DIR, f"{validate_job_id(entry_id)}.json")
    p.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return existing
