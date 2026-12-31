"""Verify every external runtime import in edumotion/backend is declared in requirements.txt."""

from __future__ import annotations

import ast
import importlib
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parent
REQ_FILE = ROOT_DIR / "requirements.txt"

IMPORT_TO_DIST = {
    "PIL": "pillow",
    "kokoro_onnx": "kokoro-onnx",
    "piper_tts": "piper-tts",
    "piper": "piper-tts",
    "numpy": "numpy",
    "uharfbuzz": "uharfbuzz",
    "pyttsx3": "pyttsx3",
    "ollama": "ollama",
    "onnxruntime": "onnxruntime",
}


def _declared_packages() -> dict[str, str]:
    pkgs: dict[str, str] = {}
    for line in REQ_FILE.read_text(encoding="utf-8").splitlines():
        s = line.split("#", 1)[0].split(";", 1)[0].strip()
        if not s:
            continue
        m = re.match(r"^([A-Za-z0-9_.-]+)\s*==\s*([A-Za-z0-9_.+-]+)$", s)
        assert m, f"Dependency must be pinned with '==' in requirements.txt: {s!r}"
        pkgs[m.group(1).lower()] = m.group(2)
    return pkgs


def test_requirements_covers_all_backend_imports() -> None:
    assert REQ_FILE.exists(), "requirements.txt missing at repo root"
    declared = _declared_packages()
    std = sys.stdlib_module_names
    local = {p.stem for p in BACKEND_DIR.glob("*.py")}

    external: set[str] = set()
    for p in sorted(BACKEND_DIR.glob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    external.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                external.add(node.module.split(".")[0])

    ext_imports = sorted(i for i in external if i not in std and i not in local)
    assert ext_imports, "Expected external runtime imports"
    for mod in ext_imports:
        dist = IMPORT_TO_DIST.get(mod, mod.lower().replace("_", "-"))
        assert dist in declared, f"Import {mod!r} (dist {dist!r}) missing from requirements.txt"
        importlib.import_module(mod if mod != "piper_tts" else "piper")
    print(f"PASS: test_requirements_covers_all_backend_imports ({len(ext_imports)} imports, {len(declared)} pinned packages)")


if __name__ == "__main__":
    test_requirements_covers_all_backend_imports()
