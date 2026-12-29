"""Offline text preprocessing for natural TTS speech and clean math display."""

from __future__ import annotations

import re

SUBSCRIPTS = str.maketrans("0123456789+-=()aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ")
SUPERSCRIPTS = str.maketrans("0123456789+-=()in", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁱⁿ")

_DISPLAY_LATEX_MAP = (
    (r"\\frac\{([^}]+)\}\{([^}]+)\}", r"(\1 / \2)"),
    (r"\\sqrt\{([^}]+)\}", r"√(\1)"),
    (r"\\cdot", "·"),
    (r"\\times", "×"),
    (r"\\div", "÷"),
    (r"\\pm", "±"),
    (r"\\neq", "≠"),
    (r"\\leq", "≤"),
    (r"\\geq", "≥"),
    (r"\\approx", "≈"),
    (r"\\rightarrow|\\to", "→"),
    (r"\\leftarrow", "←"),
    (r"\\Delta", "Δ"),
    (r"\\delta", "δ"),
    (r"\\theta", "θ"),
    (r"\\omega", "ω"),
    (r"\\lambda", "λ"),
    (r"\\pi", "π"),
    (r"\\mu", "μ"),
    (r"\\phi|\\Phi", "Φ"),
    (r"\\Sigma", "Σ"),
    (r"\\alpha", "α"),
    (r"\\beta", "β"),
    (r"\\gamma", "γ"),
    (r"\\infty", "∞"),
)

_SUB_TOKEN_RE = re.compile(r"([A-Za-z0-9])_\{([^}]{1,8})\}")
_SUB_SINGLE_RE = re.compile(r"([A-Za-z0-9])_([A-Za-z0-9])")
_SUP_TOKEN_RE = re.compile(r"([A-Za-z0-9\)\]])\^\{([^}]{1,6})\}")
_SUP_SINGLE_RE = re.compile(r"([A-Za-z0-9\)\]])\^([0-9n])")


def clean_display_math(text: str) -> str:
    """Convert raw LaTeX ($x_{n+1} = f(x_n)$) into clean Unicode math for frames & UI."""
    if not text:
        return ""
    out = text
    out = out.replace("$$", "").replace("$", "").replace("**", "").replace("*", "").replace("`", "")
    for pat, repl in _DISPLAY_LATEX_MAP:
        out = re.sub(pat, repl, out)
    out = out.replace("->", "→").replace("<=", "≤").replace(">=", "≥").replace("!=", "≠")
    out = _SUB_TOKEN_RE.sub(lambda m: m.group(1) + m.group(2).translate(SUBSCRIPTS), out)
    out = _SUB_SINGLE_RE.sub(lambda m: m.group(1) + m.group(2).translate(SUBSCRIPTS), out)
    out = _SUP_TOKEN_RE.sub(lambda m: m.group(1) + m.group(2).translate(SUPERSCRIPTS), out)
    out = _SUP_SINGLE_RE.sub(lambda m: m.group(1) + m.group(2).translate(SUPERSCRIPTS), out)
    # Strip any remaining stray LaTeX braces/backslashes cleanly
    out = re.sub(r"\\([a-zA-Z]+)", r"\1", out)
    out = out.replace("{", "").replace("}", "")
    return re.sub(r"\s{2,}", " ", out).strip()


def _spoken_latex_expr(expr: str) -> str:
    s = expr.strip()
    s = re.sub(r"\\frac\{d([^}]*)\}\{d([^}]+)\}", lambda m: f"the derivative of {m.group(1) or 'the function'} with respect to {m.group(2)}", s)
    s = re.sub(r"\\frac\{([^}]+)\}\{([^}]+)\}", r"\1 over \2", s)
    s = re.sub(r"\\sqrt\{([^}]+)\}", r"the square root of \1", s)
    s = re.sub(r"\\Delta\s*", "delta ", s)
    s = re.sub(r"\\Phi\s*", "phi ", s)
    s = re.sub(r"\\pi\b", "pi", s)
    s = re.sub(r"\\theta\b", "theta", s)
    s = re.sub(r"\\omega\b", "omega", s)
    s = re.sub(r"\\lambda\b", "lambda", s)
    s = re.sub(r"\\times|\\cdot", " times ", s)
    s = re.sub(r"\\approx", " is approximately ", s)
    s = re.sub(r"\\neq", " is not equal to ", s)
    s = re.sub(r"\\leq", " is less than or equal to ", s)
    s = re.sub(r"\\geq", " is greater than or equal to ", s)
    s = re.sub(r"\\rightarrow|\\to", " leads to ", s)
    # Spoken subscripts & functions: x_{n+1} -> x sub n plus 1, f(x_n) -> f of x sub n
    s = re.sub(r"([A-Za-z])_\{([^}]+)\}", lambda m: f"{m.group(1)} sub {m.group(2)}", s)
    s = re.sub(r"([A-Za-z])_([A-Za-z0-9])", r"\1 sub \2", s)
    s = re.sub(r"\^2\b|\^\{2\}", " squared", s)
    s = re.sub(r"\^3\b|\^\{3\}", " cubed", s)
    s = re.sub(r"\^\{([^}]+)\}|\^([A-Za-z0-9]+)", lambda m: f" to the power of {m.group(1) or m.group(2)}", s)
    s = re.sub(r"\b([a-zA-Z])\(([^)]+)\)", r"\1 of \2", s)
    s = s.replace("=", " equals ").replace("+", " plus ")
    s = re.sub(r"(?<!sub )\s*-\s*", " minus ", s)
    s = s.replace("/", " divided by ")
    s = s.replace("{", " ").replace("}", " ").replace("\\", " ")
    return re.sub(r"\s{2,}", " ", s).strip()


def prepare_for_tts(text: str) -> str:
    """Turn educational narration into clean, natural spoken text for neural/SAPI5 TTS."""
    if not text:
        return ""
    out = text.strip()
    # Replace inline LaTeX math $...$ and $$...$$ with spoken form
    out = re.sub(r"\$\$([^$]+)\$\$", lambda m: _spoken_latex_expr(m.group(1)), out)
    out = re.sub(r"\$([^$]+)\$", lambda m: _spoken_latex_expr(m.group(1)), out)

    # Expand common chemical formulas & scientific abbreviations
    chem_map = [
        (r"\bCO2\b|\bCO₂\b", "carbon dioxide"),
        (r"\bH2O\b|\bH₂O\b", "water"),
        (r"\bO2\b|\bO₂\b", "oxygen"),
        (r"\bN2\b|\bN₂\b", "nitrogen"),
        (r"\bATP\b", "A T P"),
        (r"\bDNA\b", "D N A"),
        (r"\bRNA\b", "R N A"),
        (r"\bCPU\b", "C P U"),
        (r"\bEMF\b", "E M F"),
        (r"\bAC\b", "A C"),
        (r"\bDC\b", "D C"),
        (r"\be\.g\.,?\s*", "for example, "),
        (r"\bi\.e\.,?\s*", "that is, "),
        (r"\bvs\.\s*", "versus "),
        (r"\bapprox\.\s*", "approximately "),
    ]
    for pat, repl in chem_map:
        out = re.sub(pat, repl, out)

    # Unicode symbols and arrows
    out = out.replace("→", " leads to ").replace("->", " leads to ")
    out = out.replace("≠", " does not equal ").replace("≈", " approximately ")
    out = out.replace("≤", " is less than or equal to ").replace("≥", " is greater than or equal to ")
    out = out.replace("×", " times ").replace("÷", " divided by ")
    out = out.replace("Δ", "delta ").replace("π", "pi ").replace("Ω", "ohms ")
    out = out.replace("²", " squared").replace("³", " cubed")
    out = out.replace("—", ", ").replace("–", ", ")

    # Units (only when preceded by a digit)
    out = re.sub(r"(\d)\s*m/s\b", r"\1 meters per second", out)
    out = re.sub(r"(\d)\s*km/s\b", r"\1 kilometers per second", out)
    out = re.sub(r"(\d)\s*km/h\b", r"\1 kilometers per hour", out)
    out = re.sub(r"(\d)\s*Hz\b", r"\1 hertz", out)

    # Clean stray markup / quotes / whitespace
    out = out.replace("`", "").replace("*", "").replace("$", "")
    # Slight breath after semicolons and colons
    out = out.replace(";", ",")
    out = re.sub(r"\s{2,}", " ", out).strip()
    return out
