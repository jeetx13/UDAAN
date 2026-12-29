"""Safe deterministic mathematical & quiz validator (ZERO eval/exec).

Uses Python stdlib `fractions.Fraction` and `decimal.Decimal` to verify:
- Fraction & arithmetic equalities (e.g., 1/2 + 1/3 = 5/6 vs. 2/5).
- Impossible probabilities (> 1 or < 0, e.g., "53 out of 51").
- General dependent/independent draw-probability quiz problems (decks of cards,
  marbles, colored balls, ranks, suits — with or without replacement).
- Quiz option hygiene (unique options, no duplicate "Option A:" prefixes,
  exactly one option matching the answer key).

Accuracy statuses are honest and distinct:
- "deterministically_verified" : checked by exact local Fraction/Decimal computation.
- "cross_checked_local"        : checked by a second local Ollama review pass only.
- "needs_manual_verification"  : could not be verified automatically; human review advised.
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Any

# ---------- Word-to-number parser (safe, covers 0..100 cleanly) ----------

_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


def _words_to_int(text: str) -> int | None:
    s = re.sub(r"[^a-z0-9\s-]", "", text.lower()).strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    tokens = re.split(r"[\s-]+", s)
    if len(tokens) == 1:
        if tokens[0] in _ONES:
            return _ONES[tokens[0]]
        if tokens[0] in _TENS:
            return _TENS[tokens[0]]
    if len(tokens) == 2 and tokens[0] in _TENS and tokens[1] in _ONES:
        return _TENS[tokens[0]] + _ONES[tokens[1]]
    return None


def strip_option_prefix(opt: str) -> str:
    """Remove redundant 'Option A:' / 'A.' / 'B)' prefixes from MCQ option strings."""
    cleaned = re.sub(r"^\s*(?:option\s+)?[A-D]\s*[:\.\)\-]\s*", "", opt.strip(), flags=re.IGNORECASE)
    return cleaned.strip() or opt.strip()


def _extract_probability_fraction(text: str) -> Fraction | None:
    """Extract a probability ratio from digits ('25/51'), '25 out of 51', words, or '49%'."""
    t = text.strip().lower()
    m_frac = re.search(r"(-?\d+)\s*(?:/|over|out of)\s*(\d+)", t)
    if m_frac:
        den = int(m_frac.group(2))
        if den > 0:
            return Fraction(int(m_frac.group(1)), den)
    # Word ratio: e.g. "twenty-five out of fifty-one" or "one out of fifty-two"
    num_pat = r"(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[-\s](?:one|two|three|four|five|six|seven|eight|nine))?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|\d+)"
    m_words = re.search(rf"\b({num_pat})\s+(?:out of|over|in)\s+({num_pat})\b", t)
    if m_words:
        n = _words_to_int(m_words.group(1))
        d = _words_to_int(m_words.group(2))
        if n is not None and d is not None and d > 0:
            return Fraction(n, d)
    m_pct = re.search(r"(-?\d+(?:\.\d+)?)\s*%", t)
    if m_pct:
        return Fraction(round(float(m_pct.group(1))), 100)
    return None


def _find_all_word_or_digit_ratios(text: str) -> list[tuple[str, Fraction]]:
    """Return all explicit 'X out of Y' / 'X/Y' ratios mentioned in text."""
    results: list[tuple[str, Fraction]] = []
    num_pat = r"(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[-\s](?:one|two|three|four|five|six|seven|eight|nine))?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|\d+)"
    for m in re.finditer(rf"\b({num_pat})\s+(?:out of|over)\s+({num_pat})\b", text, flags=re.IGNORECASE):
        n = _words_to_int(m.group(1))
        d = _words_to_int(m.group(2))
        if n is not None and d is not None and d > 0:
            results.append((m.group(0), Fraction(n, d)))
    for m in re.finditer(r"(\d+)\s*/\s*(\d+)", text):
        n, d = int(m.group(1)), int(m.group(2))
        if d > 0:
            results.append((m.group(0), Fraction(n, d)))
    return results


# ---------- Safe arithmetic / fraction equation checker ----------

_TERM_RE = re.compile(r"([+-]?)\s*(\d+)\s*/\s*(\d+)|([+-]?)\s*(\d+)")
_EQ_SIDE_RE = re.compile(r"^\s*(?:[+-]?\s*\d+(?:\s*/\s*[1-9]\d*)?\s*)+$")


def _eval_simple_side(side: str) -> Fraction | None:
    """Safely evaluate sums/differences of integers and simple fractions (no eval!)."""
    if not _EQ_SIDE_RE.match(side):
        return None
    total = Fraction(0)
    pos = 0
    found = False
    for m in _TERM_RE.finditer(side):
        if m.group(2) is not None:
            sign = -1 if m.group(1) == "-" else 1
            den = int(m.group(3))
            if den == 0:
                return None
            total += sign * Fraction(int(m.group(2)), den)
            found = True
        elif m.group(5) is not None:
            sign = -1 if m.group(4) == "-" else 1
            total += sign * Fraction(int(m.group(5)), 1)
            found = True
        pos = m.end()
    return total if found else None


def check_simple_equations(text: str) -> list[str]:
    """Find explicit pure numeric/fraction equalities (like '1/2 + 1/3 = 2/5') and verify them."""
    issues: list[str] = []
    # Only flag concrete numeric equations where BOTH sides are pure numbers/fractions/+/-
    for m in re.finditer(r"(?<![A-Za-z0-9_])((?:\d+(?:/\d+)?\s*[+-]\s*)*\d+(?:/\d+)?\s*=\s*(?:\d+(?:/\d+)?\s*[+-]\s*)*\d+(?:/\d+)?)(?![A-Za-z0-9_])", text):
        eq = m.group(1).strip()
        if "=" not in eq:
            continue
        sides = eq.split("=")
        vals = [_eval_simple_side(s) for s in sides]
        if all(v is not None for v in vals) and len(set(vals)) > 1:
            issues.append(f"Arithmetic mismatch detected: '{eq}' is not equal.")
    return issues


# ---------- General sequential probability problem solver ----------

_CARD_GROUPS = {
    "red": 26,
    "black": 26,
    "heart": 13, "hearts": 13,
    "spade": 13, "spades": 13,
    "diamond": 13, "diamonds": 13,
    "club": 13, "clubs": 13,
    "ace": 4, "aces": 4,
    "king": 4, "kings": 4,
    "queen": 4, "queens": 4,
    "jack": 4, "jacks": 4,
    "face card": 12, "face cards": 12,
}


def _solve_deck_or_urn_probability(question: str, context: str = "") -> dict[str, Any] | None:
    """Solve simple 1-step conditional draw probability problems deterministically."""
    q = question.lower()
    full = f"{context} {question}".lower()

    if "probability" not in q and "chance" not in q and "odds" not in q:
        return None

    without_replacement = any(
        p in q for p in ("without replacement", "do not replace", "not replace", "not put it back", "keep it out", "kept out", "don't replace", "without putting")
    )
    with_replacement = (not without_replacement) and any(
        p in q for p in ("with replacement", "put it back", "put back", "replace it")
    )
    if not (without_replacement or with_replacement):
        return None

    # Case 1 (most specific first): Explicit urn / bag / jar / box counts ("N red and M blue ...")
    m_pair = re.search(r"(\d+)\s+(red|blue|green|yellow|white|black)\s+(?:marbles?|balls?|tokens?|cards?|socks?)\s+and\s+(\d+)\s+(red|blue|green|yellow|white|black)", q)
    if m_pair:
        c1, col1, c2, col2 = int(m_pair.group(1)), m_pair.group(2), int(m_pair.group(3)), m_pair.group(4)
        total = c1 + c2
        if re.search(rf"(?:draw|pick|pull)\w*\s+(?:one|a|1)\s+{col1}", q) and any(k in q for k in (f"another {col1}", f"also {col1}", f"second {col1}")):
            if without_replacement and total > 1 and c1 > 0:
                num, den = c1 - 1, total - 1
                return {
                    "exact_fraction": Fraction(num, den),
                    "raw_num": num,
                    "raw_den": den,
                    "explanation": f"Starting with {c1} {col1} out of {total}, removing one {col1} without replacement leaves {num} {col1} out of {den}, giving {num}/{den}.",
                    "distractors": [f"{c1}/{total}", f"{c2}/{den}"],
                }
            if with_replacement and total > 0:
                return {
                    "exact_fraction": Fraction(c1, total),
                    "raw_num": c1,
                    "raw_den": total,
                    "explanation": f"With replacement, the bag stays at {c1} {col1} out of {total}, so the probability remains {c1}/{total}.",
                    "distractors": [f"{max(0, c1 - 1)}/{max(1, total - 1)}", f"{c2}/{total}"],
                }

    # Case 2: Standard 52-card deck problem (STRICT word boundaries so "replacement" never matches "ace"!)
    if re.search(r"\b(?:cards?|deck|spades?|hearts?|diamonds?|clubs?|aces?|kings?|queens?|jacks?)\b", full):
        total = 52
        matched_cat = None
        for cat in ("face card", "face cards", "red", "black", "hearts", "heart", "spades", "spade", "diamonds", "diamond", "clubs", "club", "aces", "ace", "kings", "king", "queens", "queen", "jacks", "jack"):
            if re.search(rf"\b{re.escape(cat)}\b", q):
                matched_cat = cat
                break
        if matched_cat:
            init_count = _CARD_GROUPS[matched_cat]
            same_target = any(k in q for k in ("also ", "another ", "second " + matched_cat.split()[0], "same color", "same suit", f"is {matched_cat}"))
            if not same_target:
                hits = re.findall(rf"\b{re.escape(matched_cat.rstrip('s'))}s?\b", q)
                same_target = len(hits) >= 2
            if same_target:
                if without_replacement:
                    num = init_count - 1
                    den = total - 1
                    explanation = (
                        f"A standard 52-card deck has {init_count} {matched_cat.rstrip('s')} cards. "
                        f"After drawing one without replacement, {num} remain out of {den} total cards, "
                        f"so the probability is {num}/{den} ({round(num / den * 100, 1)}%)."
                    )
                else:
                    num = init_count
                    den = total
                    explanation = (
                        f"Because the card is replaced, the deck still has {num} {matched_cat.rstrip('s')} cards "
                        f"out of {den} total, so the probability stays {num}/{den}."
                    )
                return {
                    "exact_fraction": Fraction(num, den),
                    "raw_num": num,
                    "raw_den": den,
                    "explanation": explanation,
                    "distractors": [
                        f"{init_count}/{total}",
                        f"{max(1, num - 1)}/{den}" if without_replacement else f"{max(1, num - 1)}/{total - 1}",
                    ],
                }

    return None


def _format_fraction_label(num: int, den: int) -> str:
    f = Fraction(num, den)
    if f.numerator != num or f.denominator != den:
        return f"{num}/{den} ({f.numerator}/{f.denominator})"
    return f"{num}/{den}"


def validate_and_repair_lesson_math(lesson: dict[str, Any]) -> dict[str, Any]:
    """Deterministically check equations, probabilities, and quiz answer integrity.

    Mutates only malformed quiz prefixes/keys or provably wrong solved quiz
    options (never silently alters uncertain prose!). Returns a structured
    report detailing every check and status honestly.
    """
    issues: list[str] = []
    repairs: list[str] = []
    checks_run: list[str] = []
    det_verified = False

    # 1. Clean redundant 'Option A:' prefixes inside quiz options
    qc = lesson.get("quick_check")
    if isinstance(qc, dict):
        raw_opts = list(qc.get("options") or [])
        cleaned_opts = [strip_option_prefix(str(o)) for o in raw_opts if str(o).strip()]
        # Deduplicate while preserving order
        unique_opts: list[str] = []
        for o in cleaned_opts:
            if o not in unique_opts:
                unique_opts.append(o)
        if unique_opts != raw_opts:
            qc["options"] = unique_opts
            repairs.append("Removed duplicate option-letter prefixes or duplicate options.")
        # Re-align correct_answer after prefix stripping
        raw_ans = strip_option_prefix(str(qc.get("correct_answer") or ""))
        if raw_ans in unique_opts:
            qc["correct_answer"] = raw_ans
        elif unique_opts:
            match = next((o for o in unique_opts if raw_ans.lower() in o.lower() or o.lower() in raw_ans.lower()), None)
            if match:
                qc["correct_answer"] = match
            else:
                issues.append(f"Quiz correct answer '{raw_ans}' did not match any option.")

    # 2. Check impossible probabilities (> 1) anywhere in narration, recap, or quiz explanation
    prob_context = " ".join([
        str(lesson.get("topic", "")),
        str(lesson.get("story_arc", "")),
        " ".join(str(s.get("narration", "")) for s in (lesson.get("scenes") or [])),
        str((qc or {}).get("question", "")),
        str((qc or {}).get("explanation", "")),
    ])
    is_prob_lesson = any(k in prob_context.lower() for k in ("probability", "odds", "chance", "deck of cards", "without replacement"))

    if is_prob_lesson and isinstance(qc, dict):
        checks_run.append("probability_bounds")
        exp_ratios = _find_all_word_or_digit_ratios(str(qc.get("explanation", "")))
        for raw_txt, frac in exp_ratios:
            if frac > 1 or frac < 0:
                issues.append(f"Impossible probability in quiz explanation: '{raw_txt}' ({float(frac):.2f} > 1).")

    # 3. Check simple pure numeric/fraction equations across scenes & recap
    checks_run.append("numeric_equations")
    for sc in lesson.get("scenes") or []:
        for field in ("formula", "narration", "key_fact"):
            found = check_simple_equations(str(sc.get(field, "")))
            for iss in found:
                issues.append(f"Scene {sc.get('scene_number')}: {iss}")

    # 4. Deterministically solve & verify sequential card/urn probability quizzes
    if isinstance(qc, dict):
        solved = _solve_deck_or_urn_probability(str(qc.get("question", "")), context=str(lesson.get("topic", "")))
        if solved is not None:
            checks_run.append("deterministic_probability_quiz")
            target: Fraction = solved["exact_fraction"]
            matching_opts = [
                o for o in qc["options"]
                if (ef := _extract_probability_fraction(o)) is not None and ef == target
            ]
            # Verify explanation doesn't state an impossible probability
            exp_bad = any(frac > 1 or frac < 0 for _, frac in _find_all_word_or_digit_ratios(str(qc.get("explanation", ""))))

            if len(matching_opts) == 1 and qc.get("correct_answer") == matching_opts[0] and not exp_bad:
                det_verified = True
            else:
                issues.append(
                    f"Quiz mismatch detected for sequential probability problem: expected {solved['raw_num']}/{solved['raw_den']} "
                    f"(exact {target.numerator}/{target.denominator}), found {len(matching_opts)} matching option(s)."
                )
                correct_label = _format_fraction_label(solved["raw_num"], solved["raw_den"])
                new_opts = [correct_label]
                for dist in solved["distractors"]:
                    d_frac = _extract_probability_fraction(dist)
                    if d_frac is not None and d_frac != target and dist not in new_opts:
                        new_opts.append(dist)
                # Ensure 3 distinct valid options
                alt_num = max(1, solved["raw_num"] - 2) if solved["raw_num"] > 2 else solved["raw_num"] + 2
                fallback_dist = f"{alt_num}/{solved['raw_den']}"
                if len(new_opts) < 3 and fallback_dist not in new_opts:
                    new_opts.append(fallback_dist)
                # Put correct option in position C (or B) deterministically for fairness
                if len(new_opts) == 3:
                    new_opts = [new_opts[1], new_opts[2], new_opts[0]]
                qc["options"] = new_opts
                qc["correct_answer"] = correct_label
                qc["explanation"] = solved["explanation"]
                repairs.append(
                    f"Deterministically repaired quiz options, answer key ({correct_label}), and explanation using exact fractions."
                )
                # Also sync the quiz scene's visual_labels if present
                for sc in lesson.get("scenes") or []:
                    if sc.get("scene_type") == "quiz" or sc.get("visual_motif") == "quiz_card":
                        sc["visual_labels"] = list(new_opts)
                det_verified = True

    if det_verified and not any("Arithmetic mismatch" in x for x in issues):
        status = "deterministically_verified"
    elif any("Arithmetic mismatch" in x or "Impossible probability" in x for x in issues) and not repairs:
        status = "needs_manual_verification"
    else:
        status = "needs_manual_verification"

    return {
        "deterministic_status": status,
        "checks_run": checks_run,
        "issues_found": issues,
        "repairs_applied": repairs,
        "deterministically_verified": det_verified,
    }
