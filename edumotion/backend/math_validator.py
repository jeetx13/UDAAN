"""Safe deterministic mathematical & quiz validator (ZERO eval/exec).

Uses Python stdlib `fractions.Fraction` to verify:
- Fractions written as digits ('1/3', '2/5', '5/15') OR words ('one third',
  'two-fifths', 'five fifteenths', 'three quarters', 'one half', 'one over two').
- Fraction & integer comparisons ('one third is larger than two fifths',
  'three is bigger than five', '1/2 < 1/4').
- Fraction sums & differences ('one half plus one third equals two fifths',
  '1/2 + 1/3 = 2/5', 'two quarters plus one quarter gives three quarters').
- Equivalent-fraction claims ('one third becomes five fifths', '1/2 = 3/4').
- Impossible probabilities (> 1 or < 0, e.g., '53 out of 51').
- Comparison & sum quizzes, plus sequential card/urn probability quizzes.
- Quiz option hygiene (unique options, stripped 'Option A:' prefixes, valid answer key).

Accuracy statuses are honest and distinct:
- "deterministically_verified" : checked by exact local Fraction computation.
- "cross_checked_local"        : checked by a second local Ollama review pass only.
- "needs_manual_verification"  : could not be verified automatically; human review advised.
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Any

# ---------- Word-to-number & ordinal parser (safe, covers 0..100 cleanly) ----------

_ONES = {
    "zero": 0, "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

_ORDINAL_DENOMS: dict[str, int] = {
    "half": 2, "halves": 2,
    "third": 3, "thirds": 3,
    "quarter": 4, "quarters": 4, "fourth": 4, "fourths": 4,
    "fifth": 5, "fifths": 5,
    "sixth": 6, "sixths": 6,
    "seventh": 7, "sevenths": 7,
    "eighth": 8, "eighths": 8,
    "ninth": 9, "ninths": 9,
    "tenth": 10, "tenths": 10,
    "eleventh": 11, "elevenths": 11,
    "twelfth": 12, "twelfths": 12,
    "thirteenth": 13, "thirteenths": 13,
    "fourteenth": 14, "fourteenths": 14,
    "fifteenth": 15, "fifteenths": 15,
    "sixteenth": 16, "sixteenths": 16,
    "seventeenth": 17, "seventeenths": 17,
    "eighteenth": 18, "eighteenths": 18,
    "nineteenth": 19, "nineteenths": 19,
    "twentieth": 20, "twentieths": 20,
    "twenty-fifth": 25, "twenty fifth": 25, "twenty-fifths": 25, "twenty fifths": 25,
    "thirtieth": 30, "thirtieths": 30,
    "fortieth": 40, "fortieths": 40,
    "fiftieth": 50, "fiftieths": 50,
    "hundredth": 100, "hundredths": 100,
}

_NUM_WORD_PAT = (
    r"(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
    r"(?:[-\s](?:one|two|three|four|five|six|seven|eight|nine))?"
    r"|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|\d+)"
)
_ORD_PAT = "|".join(sorted((re.escape(k) for k in _ORDINAL_DENOMS), key=len, reverse=True))
_ORD_PAT = _ORD_PAT.replace(r"\ ", r"[-\s]")

# Any fraction token: "1/3", "1 over 3", "one over two", "one third", "two-fifths", "a quarter"
_FRAC_EXPR_PAT = (
    rf"(?:\d+\s*/\s*\d+"
    rf"|(?:a|an|{_NUM_WORD_PAT})\s+over\s+{_NUM_WORD_PAT}"
    rf"|(?:a|an|{_NUM_WORD_PAT})[-\s]+(?:{_ORD_PAT}))"
)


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


def parse_fraction_expr(expr: str) -> Fraction | None:
    """Parse a single fraction written in digits or English words into an exact Fraction."""
    if not expr:
        return None
    s = re.sub(r"\s+", " ", expr.strip().lower()).rstrip(".,;:?!")
    m_slash = re.fullmatch(r"(-?\d+)\s*/\s*(\d+)", s)
    if m_slash:
        den = int(m_slash.group(2))
        return Fraction(int(m_slash.group(1)), den) if den > 0 else None

    m_over = re.fullmatch(rf"({r'a|an|' + _NUM_WORD_PAT})\s+(?:over|out of)\s+({_NUM_WORD_PAT})", s)
    if m_over:
        n = _words_to_int(m_over.group(1))
        d = _words_to_int(m_over.group(2))
        return Fraction(n, d) if (n is not None and d is not None and d > 0) else None

    # Ordinal denominator: "one third", "two-fifths", "five fifteenths", "a quarter"
    m_ord = re.fullmatch(rf"(a|an|{_NUM_WORD_PAT})[-\s]+({_ORD_PAT})", s)
    if m_ord:
        n = _words_to_int(m_ord.group(1))
        d_key = re.sub(r"[-\s]+", " ", m_ord.group(2).strip())
        d = _ORDINAL_DENOMS.get(d_key) or _ORDINAL_DENOMS.get(d_key.replace(" ", "-"))
        return Fraction(n, d) if (n is not None and d is not None and d > 0) else None

    # Standalone percentage (only for probability/comparison option parsing)
    return None


def _parse_int_or_frac(expr: str) -> Fraction | None:
    f = parse_fraction_expr(expr)
    if f is not None:
        return f
    n = _words_to_int(expr)
    return Fraction(n, 1) if n is not None else None


def strip_option_prefix(opt: str) -> str:
    """Remove redundant 'Option A:' / 'A.' / 'B)' prefixes from MCQ option strings."""
    cleaned = re.sub(r"^\s*(?:option\s+)?[A-D]\s*[:\.\)\-]\s*", "", opt.strip(), flags=re.IGNORECASE)
    return cleaned.strip() or opt.strip()


def _extract_probability_fraction(text: str) -> Fraction | None:
    """Extract a ratio/fraction from digits ('25/51'), words ('one third'), or '49%'."""
    t = text.strip().lower()
    m_frac = re.search(r"(-?\d+)\s*(?:/|over|out of)\s*(\d+)", t)
    if m_frac:
        den = int(m_frac.group(2))
        if den > 0:
            return Fraction(int(m_frac.group(1)), den)
    m_words = re.search(rf"\b({_NUM_WORD_PAT})\s+(?:out of|over|in)\s+({_NUM_WORD_PAT})\b", t)
    if m_words:
        n = _words_to_int(m_words.group(1))
        d = _words_to_int(m_words.group(2))
        if n is not None and d is not None and d > 0:
            return Fraction(n, d)
    m_ord = re.search(rf"\b({_FRAC_EXPR_PAT})\b", t)
    if m_ord:
        pf = parse_fraction_expr(m_ord.group(1))
        if pf is not None:
            return pf
    m_pct = re.search(r"(-?\d+(?:\.\d+)?)\s*%", t)
    if m_pct:
        return Fraction(round(float(m_pct.group(1))), 100)
    return None


def _find_all_word_or_digit_ratios(text: str) -> list[tuple[str, Fraction]]:
    """Return all explicit 'X out of Y' / 'X/Y' ratios mentioned in text."""
    results: list[tuple[str, Fraction]] = []
    for m in re.finditer(rf"\b({_NUM_WORD_PAT})\s+(?:out of|over)\s+({_NUM_WORD_PAT})\b", text, flags=re.IGNORECASE):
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
    return total if found else None


_AFTER_MISTAKE_LABEL_RE = re.compile(
    r"^\s*(?:"
    r"\(\s*(?:wrong|incorrect|mistake|false|error|bad|not\s+right|not\s+equal|common\s+mistake|common\s+error|wrong\s+way|incorrect\s+way)\s*\)"
    r"|\[\s*(?:wrong|incorrect|mistake|false|error)\s*\]"
    r"|[-—–:]\s*(?:wrong|incorrect|mistake|false|not\s+right|common\s+mistake)\b"
    r"|\s+is\s+(?:wrong|incorrect|false|a\s+mistake|not\s+right|not\s+equal)\b"
    r")",
    re.IGNORECASE,
)

_BEFORE_MISTAKE_LABEL_RE = re.compile(
    r"\b(?:wrong\s+example|incorrect\s+example|common\s+mistake|mistake|wrong|incorrect|do\s+not\s+write|don['’]t\s+write|never\s+write)\s*[:—–-]\s*$",
    re.IGNORECASE,
)

_PROHIBITION_BEFORE_RE = re.compile(r"^(?:do\s+not\s+write|don['’]t\s+write|never\s+write)\b", re.IGNORECASE)

_NEGATED_LABEL_PREFIX_RE = re.compile(
    r"(?:"
    r"\b(?:not|never|no|hardly|barely|without|cannot|can['’]?t|won['’]?t|"
    r"isn['’]?t|aren['’]?t|wasn['’]?t|weren['’]?t|doesn['’]?t|don['’]?t|didn['’]?t|ain['’]?t)"
    r"|\bfar\s+from"
    r")"
    r"\s+(?:(?:a|an|the|any|being|really|even|at\s+all|actually|just|merely|necessarily|strictly|completely|totally|very|that)\s+)*$",
    re.IGNORECASE,
)


def _is_expression_labelled_wrong(text: str, start: int, end: int) -> bool:
    """Return True ONLY when the exact matched expression carries an explicit mistake label
    immediately before or after it (e.g. '1/2 + 1/3 = 2/5 (WRONG)'). Never exempts neighbouring
    unlabelled expressions in the same sentence, and never exempts negated labels such as
    'not wrong', 'isn't incorrect', or 'not a mistake'.
    """
    after = text[end : end + 36]
    if _AFTER_MISTAKE_LABEL_RE.match(after):
        return True
    before = text[max(0, start - 64) : start]
    m_before = _BEFORE_MISTAKE_LABEL_RE.search(before)
    if m_before:
        matched = m_before.group(0)
        if _PROHIBITION_BEFORE_RE.match(matched):
            return True
        prefix = before[: m_before.start()]
        if _NEGATED_LABEL_PREFIX_RE.search(prefix):
            return False
        return True
    return False


def check_simple_equations(text: str, allow_mistake_labels: bool = True) -> list[str]:
    """Find explicit pure numeric/fraction equalities (like '1/2 + 1/3 = 2/5') and verify them."""
    issues: list[str] = []
    for m in re.finditer(r"(?<![A-Za-z0-9_])((?:\d+(?:/\d+)?\s*[+-]\s*)*\d+(?:/\d+)?\s*=\s*(?:\d+(?:/\d+)?\s*[+-]\s*)*\d+(?:/\d+)?)(?![A-Za-z0-9_])", text):
        if allow_mistake_labels and _is_expression_labelled_wrong(text, m.start(1), m.end(1)):
            continue
        eq = m.group(1).strip()
        if "=" not in eq:
            continue
        sides = eq.split("=")
        vals = [_eval_simple_side(s) for s in sides]
        if all(v is not None for v in vals) and len(set(vals)) > 1:
            issues.append(f"Arithmetic mismatch detected: '{eq}' is not equal.")
    return issues


def _is_inside_attributed_myth(clause_prefix: str) -> bool:
    """Avoid false-flagging explicitly attributed wrong beliefs ('many students wrongly think 1/4 > 1/2')."""
    low = clause_prefix.lower()
    if re.search(r"\b(?:actually|in reality|instead|correctly|truth is|fact is)\b", low):
        return False
    return bool(re.search(r"\b(?:think|thinks|believe|believes|assume|assumes|wrongly|mistakenly|falsely|myth|misconception|claim|claims)\b", low))


_CMP_OP_PAT = (
    r"(?:is\s+(?:actually\s+)?|are\s+(?:actually\s+)?)"
    r"(?:(?P<gt>larger|greater|bigger|more)\s+than|"
    r"(?P<lt>smaller|less|fewer)\s+than|"
    r"(?P<eq>equal\s+to|the\s+same\s+(?:size\s+)?as|equivalent\s+to))"
    r"|(?P<sym_gt>>)|(?P<sym_lt><)"
)

_EQUIV_VERB_PAT = r"(?:becomes?|turns?\s+into|converts?\s+(?:to|into)|equals?|simplifies\s+to|reduces\s+to)"


def check_fraction_claims(text: str, allow_mistake_labels: bool = True) -> list[str]:
    """Check fraction & integer comparisons, sums, differences, and equivalences in words or digits."""
    if not text or not text.strip():
        return []
    issues: list[str] = []
    seen: set[str] = set()

    def _add(msg: str) -> None:
        if msg not in seen:
            seen.add(msg)
            issues.append(msg)

    # Split into sentences so "myth" cues don't leak across sentence boundaries
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    for sent in sentences:
        # 1. Pure numeric equations already handled cleanly (keep here too for callers of check_fraction_claims)
        for eq_iss in check_simple_equations(sent, allow_mistake_labels=allow_mistake_labels):
            _add(eq_iss)

        # 2. Fraction sums & differences: "one half plus one third equals two fifths" / "2/4 + 1/4 gives us 3/4"
        sum_re = re.compile(
            rf"\b(?P<a>{_FRAC_EXPR_PAT})\s+(?P<op>plus|\+|minus|-)\s+(?P<b>{_FRAC_EXPR_PAT})\s+"
            rf"(?:equals?|is|gives?(?:\s+us)?|makes?|=)\s+(?P<c>{_FRAC_EXPR_PAT})\b",
            re.IGNORECASE,
        )
        for m in sum_re.finditer(sent):
            if allow_mistake_labels and _is_expression_labelled_wrong(sent, m.start(), m.end()):
                continue
            if allow_mistake_labels and _is_inside_attributed_myth(sent[: m.start()]):
                continue
            fa = parse_fraction_expr(m.group("a"))
            fb = parse_fraction_expr(m.group("b"))
            fc = parse_fraction_expr(m.group("c"))
            if fa is None or fb is None or fc is None:
                continue
            op = m.group("op").lower()
            expected = fa + fb if op in ("plus", "+") else fa - fb
            if expected != fc:
                sym = "+" if op in ("plus", "+") else "-"
                _add(
                    f"False fraction arithmetic: '{m.group(0)}' is wrong "
                    f"({fa} {sym} {fb} = {expected}, not {fc})."
                )

        # 3. Fraction comparisons (words or digits): "one third is actually larger than two fifths"
        cmp_frac_re = re.compile(
            rf"\b(?P<a>{_FRAC_EXPR_PAT})\s+(?:{_CMP_OP_PAT})\s+(?P<b>{_FRAC_EXPR_PAT})\b",
            re.IGNORECASE,
        )
        for m in cmp_frac_re.finditer(sent):
            if allow_mistake_labels and _is_expression_labelled_wrong(sent, m.start(), m.end()):
                continue
            if allow_mistake_labels and _is_inside_attributed_myth(sent[: m.start()]):
                continue
            fa = parse_fraction_expr(m.group("a"))
            fb = parse_fraction_expr(m.group("b"))
            if fa is None or fb is None:
                continue
            if m.group("gt") or m.group("sym_gt"):
                if not (fa > fb):
                    _add(f"False fraction comparison: '{m.group(0)}' is wrong ({fa} is not > {fb}; exact: {fa} {'=' if fa == fb else '<'} {fb}).")
            elif m.group("lt") or m.group("sym_lt"):
                if not (fa < fb):
                    _add(f"False fraction comparison: '{m.group(0)}' is wrong ({fa} is not < {fb}; exact: {fa} {'=' if fa == fb else '>'} {fb}).")
            elif m.group("eq"):
                if fa != fb:
                    _add(f"False fraction equivalence: '{m.group(0)}' is wrong ({fa} ≠ {fb}).")

        # 4. Equivalent-fraction transformations: "one third becomes five fifths"
        equiv_re = re.compile(
            rf"\b(?P<a>{_FRAC_EXPR_PAT})\s+{_EQUIV_VERB_PAT}\s+(?P<b>{_FRAC_EXPR_PAT})\b",
            re.IGNORECASE,
        )
        for m in equiv_re.finditer(sent):
            # Skip expressions preceded by "+" or "-" ("plus 1/4 equals 3/4" handled in step 2!)
            before = sent[: m.start()].rstrip()
            if re.search(r"(?:plus|minus|[+-])\s*$", before, flags=re.IGNORECASE):
                continue
            if allow_mistake_labels and _is_expression_labelled_wrong(sent, m.start(), m.end()):
                continue
            if allow_mistake_labels and _is_inside_attributed_myth(before):
                continue
            fa = parse_fraction_expr(m.group("a"))
            fb = parse_fraction_expr(m.group("b"))
            if fa is not None and fb is not None and fa != fb:
                _add(f"False fraction equivalence: '{m.group(0)}' is wrong ({fa} ≠ {fb}).")

        # 5. Simple integer comparisons: "three is bigger than five" / "even though three is bigger than five"
        cmp_int_re = re.compile(
            rf"\b(?P<a>{_NUM_WORD_PAT})\s+is\s+(?:actually\s+)?"
            rf"(?:(?P<gt>larger|greater|bigger|more)\s+than|(?P<lt>smaller|less|fewer)\s+than)\s+"
            rf"(?P<b>{_NUM_WORD_PAT})\b",
            re.IGNORECASE,
        )
        for m in cmp_int_re.finditer(sent):
            # Avoid matching the tail of a fraction ("one third is larger than two fifths" -> skip "third")
            before = sent[: m.start()].rstrip().lower()
            if re.search(rf"\b(?:{_ORD_PAT}|/|over)$", before):
                continue
            after = sent[m.end() :].lstrip().lower()
            if re.match(rf"^(?:[-\s]+(?:{_ORD_PAT})|/|over)\b", after):
                continue
            if allow_mistake_labels and _is_expression_labelled_wrong(sent, m.start(), m.end()):
                continue
            if allow_mistake_labels and _is_inside_attributed_myth(before):
                continue
            ia = _words_to_int(m.group("a"))
            ib = _words_to_int(m.group("b"))
            if ia is None or ib is None or m.group("a").lower() in ("a", "an") or m.group("b").lower() in ("a", "an"):
                continue
            if m.group("gt") and not (ia > ib):
                _add(f"False number comparison: '{m.group(0)}' is wrong ({ia} is not > {ib}).")
            elif m.group("lt") and not (ia < ib):
                _add(f"False number comparison: '{m.group(0)}' is wrong ({ia} is not < {ib}).")

    return issues


# ---------- Deterministic fraction comparison & sum quiz solver ----------

def _solve_fraction_quiz(question: str) -> dict[str, Any] | None:
    """Solve simple fraction comparison or sum/difference MCQs deterministically."""
    q = (question or "").strip()
    low = q.lower()

    # Comparison quiz: "Which fraction is larger/greater/bigger/smaller: one third or two fifths?"
    m_cmp = re.search(
        rf"\b(?:larger|greater|bigger|smaller|less)\b.*?\b(?P<a>{_FRAC_EXPR_PAT})\s+(?:or|and|vs\.?|versus)\s+(?P<b>{_FRAC_EXPR_PAT})\b",
        low,
    )
    if m_cmp:
        fa = parse_fraction_expr(m_cmp.group("a"))
        fb = parse_fraction_expr(m_cmp.group("b"))
        if fa is not None and fb is not None:
            want_smaller = bool(re.search(r"\b(?:smaller|less)\b", low))
            if fa == fb:
                winner = "equal"
                exp = f"{fa} and {fb} are equal."
            elif (fa > fb and not want_smaller) or (fa < fb and want_smaller):
                winner = "a"
                exp = f"{m_cmp.group('a')} ({fa}) is {'smaller' if want_smaller else 'larger'} than {m_cmp.group('b')} ({fb})."
            else:
                winner = "b"
                exp = f"{m_cmp.group('b')} ({fb}) is {'smaller' if want_smaller else 'larger'} than {m_cmp.group('a')} ({fa})."
            return {
                "kind": "comparison",
                "a_text": m_cmp.group("a"),
                "b_text": m_cmp.group("b"),
                "a_frac": fa,
                "b_frac": fb,
                "winner": winner,
                "exact_fraction": fa if winner == "a" else (fb if winner == "b" else fa),
                "explanation": exp,
            }

    # Sum/difference quiz: "What is 1/2 + 1/3?" / "What is the sum of one half and one third?"
    m_sum = re.search(
        rf"(?:sum of|add)\s+(?P<a>{_FRAC_EXPR_PAT})\s+and\s+(?P<b>{_FRAC_EXPR_PAT})|"
        rf"\b(?P<a2>{_FRAC_EXPR_PAT})\s+(?:plus|\+)\s+(?P<b2>{_FRAC_EXPR_PAT})\b",
        low,
    )
    if m_sum and ("what" in low or "sum" in low or "equals" in low or "equal" in low or "total" in low):
        at = m_sum.group("a") or m_sum.group("a2")
        bt = m_sum.group("b") or m_sum.group("b2")
        fa = parse_fraction_expr(at)
        fb = parse_fraction_expr(bt)
        if fa is not None and fb is not None:
            res = fa + fb
            return {
                "kind": "sum",
                "exact_fraction": res,
                "explanation": f"{fa} + {fb} = {res.numerator}/{res.denominator}.",
            }
    return None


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


def _collect_visual_texts(scene: dict[str, Any]) -> list[str]:
    texts: list[str] = []
    for k in ("formula", "key_fact"):
        if scene.get(k):
            texts.append(str(scene[k]))
    for item in scene.get("visual_labels") or []:
        if item:
            texts.append(str(item))
    vd = scene.get("visual_data")
    if isinstance(vd, dict):
        if vd.get("formula"):
            texts.append(str(vd["formula"]))
        for k in ("labels", "points", "options"):
            for item in vd.get(k) or []:
                if item:
                    texts.append(str(item))
        for p in vd.get("parts") or []:
            if isinstance(p, dict):
                texts.append(f"{p.get('symbol', '')} {p.get('meaning', '')}".strip())
    return [t for t in texts if t.strip()]


def validate_and_repair_lesson_math(lesson: dict[str, Any]) -> dict[str, Any]:
    """Deterministically check equations, word/digit fraction claims, probabilities, and quiz integrity.

    Returns a report containing `math_errors` (unresolved deterministic math errors that
    MUST block video rendering if they persist after one rewrite!).
    """
    issues: list[str] = []
    math_errors: list[str] = []
    repairs: list[str] = []
    checks_run: list[str] = []
    det_verified = False

    def _record_math_error(msg: str) -> None:
        if msg not in issues:
            issues.append(msg)
        if msg not in math_errors:
            math_errors.append(msg)

    # 1. Clean redundant 'Option A:' prefixes inside quiz options
    qc = lesson.get("quick_check")
    if isinstance(qc, dict):
        raw_opts = list(qc.get("options") or [])
        cleaned_opts = [strip_option_prefix(str(o)) for o in raw_opts if str(o).strip()]
        unique_opts: list[str] = []
        for o in cleaned_opts:
            if o not in unique_opts:
                unique_opts.append(o)
        if unique_opts != raw_opts:
            qc["options"] = unique_opts
            repairs.append("Removed duplicate option-letter prefixes or duplicate options.")
        raw_ans = strip_option_prefix(str(qc.get("correct_answer") or ""))
        if raw_ans in unique_opts:
            qc["correct_answer"] = raw_ans
        elif unique_opts:
            match = next((o for o in unique_opts if raw_ans.lower() in o.lower() or o.lower() in raw_ans.lower()), None)
            if match:
                qc["correct_answer"] = match
            else:
                issues.append(f"Quiz correct answer '{raw_ans}' did not match any option.")

    # 2. Check impossible probabilities (> 1) anywhere in quiz explanation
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
        for raw_txt, frac in _find_all_word_or_digit_ratios(str(qc.get("explanation", ""))):
            if frac > 1 or frac < 0:
                _record_math_error(f"Impossible probability in quiz explanation: '{raw_txt}' ({float(frac):.2f} > 1).")

    # 3. Check numeric equations + word/digit fraction claims in narration, on-screen text, recap & quiz
    checks_run.append("numeric_equations")
    checks_run.append("fraction_claims")
    for sc in lesson.get("scenes") or []:
        sn = sc.get("scene_number")
        for iss in check_fraction_claims(str(sc.get("narration", ""))):
            _record_math_error(f"Scene {sn} narration: {iss}")
        for txt in _collect_visual_texts(sc):
            for iss in check_fraction_claims(txt):
                _record_math_error(f"Scene {sn} on-screen text: {iss}")

    for ri, rp in enumerate(lesson.get("recap") or [], 1):
        for iss in check_fraction_claims(str(rp)):
            _record_math_error(f"Recap {ri}: {iss}")

    if isinstance(qc, dict):
        for field in ("question", "correct_answer", "explanation"):
            allow_lbl = field != "correct_answer"
            for iss in check_fraction_claims(str(qc.get(field, "")), allow_mistake_labels=allow_lbl):
                _record_math_error(f"Quiz {field}: {iss}")
        # Check quiz option expressions only for outright false equations/equivalences (not intentionally wrong standalone options)
        for opt in qc.get("options") or []:
            if str(opt) == str(qc.get("correct_answer")):
                for iss in check_fraction_claims(str(opt), allow_mistake_labels=False):
                    _record_math_error(f"Quiz correct option: {iss}")

        # 4. Verify fraction comparison / sum MCQs deterministically
        f_solved = _solve_fraction_quiz(str(qc.get("question", "")))
        if f_solved is not None:
            checks_run.append("deterministic_fraction_quiz")
            ans_str = str(qc.get("correct_answer") or "")
            if f_solved["kind"] == "comparison":
                expected_kind = f_solved["winner"]
                ans_frac = _extract_probability_fraction(ans_str)
                ans_is_equal = "equal" in ans_str.lower() or "same" in ans_str.lower()
                ok_ans = (
                    (expected_kind == "equal" and ans_is_equal)
                    or (expected_kind != "equal" and not ans_is_equal and ans_frac == f_solved["exact_fraction"])
                )
                if ok_ans:
                    det_verified = True
                else:
                    _record_math_error(
                        f"Quiz answer error for '{qc.get('question')}': marked '{ans_str}' as correct, "
                        f"but exact answer is {f_solved['explanation']}"
                    )
            else:  # sum
                ans_frac = _extract_probability_fraction(ans_str)
                if ans_frac == f_solved["exact_fraction"]:
                    det_verified = True
                else:
                    _record_math_error(
                        f"Quiz answer error for '{qc.get('question')}': marked '{ans_str}' as correct, "
                        f"but exact answer is {f_solved['explanation']}"
                    )

        # 5. Deterministically solve & verify sequential card/urn probability quizzes
        solved = _solve_deck_or_urn_probability(str(qc.get("question", "")), context=str(lesson.get("topic", "")))
        if solved is not None:
            checks_run.append("deterministic_probability_quiz")
            target: Fraction = solved["exact_fraction"]
            matching_opts = [
                o for o in qc["options"]
                if (ef := _extract_probability_fraction(o)) is not None and ef == target
            ]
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
                alt_num = max(1, solved["raw_num"] - 2) if solved["raw_num"] > 2 else solved["raw_num"] + 2
                fallback_dist = f"{alt_num}/{solved['raw_den']}"
                if len(new_opts) < 3 and fallback_dist not in new_opts:
                    new_opts.append(fallback_dist)
                if len(new_opts) == 3:
                    new_opts = [new_opts[1], new_opts[2], new_opts[0]]
                qc["options"] = new_opts
                qc["correct_answer"] = correct_label
                qc["explanation"] = solved["explanation"]
                repairs.append(
                    f"Deterministically repaired quiz options, answer key ({correct_label}), and explanation using exact fractions."
                )
                # Remove repaired probability-bound errors so deterministic fix clears them cleanly
                math_errors = [e for e in math_errors if "Impossible probability in quiz explanation" not in e]
                for sc in lesson.get("scenes") or []:
                    if sc.get("scene_type") == "quiz" or sc.get("visual_motif") == "quiz_card":
                        sc["visual_labels"] = list(new_opts)
                        sc["visual_data"] = {"question": qc.get("question", ""), "options": list(new_opts)}
                det_verified = True

    if det_verified and not math_errors:
        status = "deterministically_verified"
    else:
        status = "needs_manual_verification"

    return {
        "deterministic_status": status,
        "checks_run": checks_run,
        "issues_found": issues,
        "math_errors": math_errors,
        "repairs_applied": repairs,
        "deterministically_verified": det_verified,
    }
