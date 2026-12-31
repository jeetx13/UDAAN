"""Automated regression suite for Phases 3, 4, 5, 7, and 8 backend modules."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from age_profiles import clamp_age, get_age_profile, list_age_profiles
from characters import check_character_name_safe, create_custom_character, list_characters, resolve_character_pose_path
from indic_text import detect_script, has_indic_script, shape_indic_glyphs, shaping_status
from lesson_library import (
    approve_library_lesson,
    edit_library_lesson,
    find_approved_lesson,
    save_library_lesson,
)
from manim_templates import compute_quadratic_x_ranges, format_quadratic_label, validate_manim_params
from pronunciation_dict import apply_pronunciation_dict, load_pronunciation_dict, tag_scene_sentences
from render_queue import SingleRenderQueue


def test_pronunciation_and_sentence_tags() -> None:
    d = load_pronunciation_dict()
    spoken = apply_pronunciation_dict("Photosynthesis uses ATP and chloroplasts.", d)
    assert "foh-toh-SIN-thuh-sis" in spoken
    assert "A T P" in spoken

    sents = tag_scene_sentences(
        "Have you ever wondered how light makes sugar? Remember, chloroplasts store energy! Great job following along.",
        scene_type="hook",
        base_speed=1.0,
    )
    assert len(sents) == 3
    tags = [s["tag"] for s in sents]
    assert tags[0] == "question", tags
    assert tags[1] == "key_point", tags
    assert tags[2] == "encouragement", tags
    assert sents[1]["speed"] < sents[2]["speed"]
    print("PASS: test_pronunciation_and_sentence_tags")


def test_age_profiles_bounds() -> None:
    assert clamp_age(2) == 4
    assert clamp_age(120) == 99
    assert get_age_profile(5)["id"] == "4-7"
    assert get_age_profile(5)["default_calm_motion"] is True
    assert get_age_profile(9)["id"] == "8-10"
    assert get_age_profile(13)["id"] == "11-15"
    assert get_age_profile(18)["id"] == "16+"
    assert len(list_age_profiles()) == 4
    print("PASS: test_age_profiles_bounds")


def test_character_plugins_and_safety_blocklist() -> None:
    chars = list_characters()
    ids = [c["id"] for c in chars]
    assert "captain_spark" in ids, ids
    assert "pip_lantern" in ids, ids
    assert resolve_character_pose_path("captain_spark", "idle") is not None
    assert resolve_character_pose_path("pip_lantern", "point") is not None
    assert resolve_character_pose_path("none", "idle") is None

    # Block copyrighted, real-person, and offensive names
    for bad in ("Spider-Man", "Pikachu", "Mario", "Einstein", "Doraemon", "fuck"):
        ok, err = check_character_name_safe(bad)
        assert not ok, f"Should have blocked {bad}"
        assert err

    # Safe original name passes
    ok, _ = check_character_name_safe("Sunny Sprout")
    assert ok
    print("PASS: test_character_plugins_and_safety_blocklist")


def test_manim_numeric_params_only() -> None:
    p = validate_manim_params("quadratic_graph", {"a": "999", "b": "not_a_num", "c": -2})
    assert p == {"a": 5.0, "b": 0.0, "c": -2.0}, p
    p2 = validate_manim_params("vector_addition", {"ax": 1.5, "ay": 2.0, "bx": -1.0, "by": 0.5})
    assert p2["ax"] == 1.5
    assert format_quadratic_label(1.0, -2.0, -1.0) == "y = x² − 2x − 1"
    assert format_quadratic_label(-1.0, 0.0, 3.0) == "y = −x² + 3"
    assert format_quadratic_label(0.0, 2.0, 0.0) == "y = 2x"
    assert format_quadratic_label(0.0, 0.0, 0.0) == "y = 0"
    ranges = compute_quadratic_x_ranges(1.0, -2.0, -1.0)
    assert len(ranges) == 1, ranges
    assert ranges[0][0] > -2.5 and ranges[0][0] < -2.0, ranges
    assert ranges[0][1] == 4.0, ranges
    print("PASS: test_manim_numeric_params_only")


def test_reviewed_library_approval_lifecycle() -> None:
    import lesson_library as ll

    with tempfile.TemporaryDirectory() as tmp:
        orig_dir = ll.REVIEWED_DIR
        ll.REVIEWED_DIR = Path(tmp)
        try:
            lesson = {"topic": "Photosynthesis Demo", "title": "Photosynthesis", "scenes": [], "recap": [], "quick_check": {}}
            saved = save_library_lesson(lesson, age_group="11-15", language="en")
            assert saved["approved"] is False
            assert saved["approval_label"] == "Unapproved draft"
            assert find_approved_lesson("Photosynthesis Demo", "11-15", "en") is None

            # AI / automated reviewer names must be refused
            try:
                approve_library_lesson(saved["id"], "Ollama")
                raise AssertionError("Should refuse AI auto-approval")
            except ValueError:
                pass

            # Human approval enables instant reuse
            app = approve_library_lesson(saved["id"], "Ms. Patel")
            assert app["approved"] is True
            assert app["reviewer"] == "Ms. Patel"
            assert find_approved_lesson("Photosynthesis Demo", "11-15", "en") is not None

            # ANY edit automatically revokes approval!
            edited = edit_library_lesson(saved["id"], {**lesson, "title": "Photosynthesis v2"})
            assert edited["approved"] is False
            assert edited["reviewer"] is None
            assert edited["approved_at"] is None
            assert find_approved_lesson("Photosynthesis Demo", "11-15", "en") is None
        finally:
            ll.REVIEWED_DIR = orig_dir
    print("PASS: test_reviewed_library_approval_lifecycle")


def test_indic_shaping_hindi_and_gujarati() -> None:
    st = shaping_status()
    assert st["font_found"], f"Nirmala.ttc expected: {st}"
    hi = "प्रकाश संश्लेषण कैसे काम करता है?"
    gu = "પ્રકાશ સંશ્લેષણ કેવી રીતે કામ કરે છે?"
    assert has_indic_script(hi) and detect_script(hi) == "deva"
    assert has_indic_script(gu) and detect_script(gu) == "gujr"
    if st["uharfbuzz_installed"]:
        g_hi = shape_indic_glyphs(hi)
        g_gu = shape_indic_glyphs(gu)
        assert g_hi and len(g_hi) > 5
        assert g_gu and len(g_gu) > 5
    print(f"PASS: test_indic_shaping_hindi_and_gujarati (uharfbuzz={st['uharfbuzz_installed']})")


def test_single_worker_render_queue_serializes() -> None:
    active_count = 0
    max_concurrent = 0
    order: list[str] = []
    lock = threading.Lock()

    def fake_worker(jid: str) -> None:
        nonlocal active_count, max_concurrent
        with lock:
            active_count += 1
            max_concurrent = max(max_concurrent, active_count)
        time.sleep(0.06)
        with lock:
            order.append(jid)
            active_count -= 1

    q = SingleRenderQueue(fake_worker)
    q.enqueue("j1")
    q.enqueue("j2")
    q.enqueue("j3")
    deadline = time.time() + 2.0
    while len(order) < 3 and time.time() < deadline:
        time.sleep(0.03)
    assert order == ["j1", "j2", "j3"], order
    assert max_concurrent == 1, f"Expected strictly 1 worker, saw {max_concurrent}"
    print("PASS: test_single_worker_render_queue_serializes")


if __name__ == "__main__":
    test_pronunciation_and_sentence_tags()
    test_age_profiles_bounds()
    test_character_plugins_and_safety_blocklist()
    test_manim_numeric_params_only()
    test_reviewed_library_approval_lifecycle()
    test_indic_shaping_hindi_and_gujarati()
    test_single_worker_render_queue_serializes()
    print("ALL PHASE 3-8 UNIT TESTS PASSED")
