import re

from app.schemas import SUPPORTED_LANGUAGES

LANGUAGE_ALIASES: dict[str, str] = {
    "py": "python",
    "python": "python",
    "python3": "python",
    "js": "javascript",
    "javascript": "javascript",
    "node": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "c++": "cpp",
    "cpp": "cpp",
    "cc": "cpp",
    "cxx": "cpp",
    "c": "c",
    "go": "go",
    "golang": "go",
    "rs": "rust",
    "rust": "rust",
}


def normalize_language(language: str | None) -> str | None:
    if not language:
        return None
    cleaned = language.strip().lower()
    if cleaned in ("", "auto", "auto-detect"):
        return None
    return LANGUAGE_ALIASES.get(cleaned, cleaned)


def is_supported_language(language: str) -> bool:
    return language in SUPPORTED_LANGUAGES


def detect_language(code: str) -> tuple[str, bool]:
    """Return (language_id, confident). Uses lightweight regex scoring."""
    scores: dict[str, int] = {lang: 0 for lang in SUPPORTED_LANGUAGES}

    patterns: list[tuple[str, str, int]] = [
        # Rust
        ("rust", r"\bfn\s+\w+\s*\(", 4),
        ("rust", r"\blet\s+mut\b", 4),
        ("rust", r"\bprintln!\s*\(", 4),
        ("rust", r"\bimpl\s+\w+", 3),
        ("rust", r"\buse\s+std::", 4),
        ("rust", r"\bVec<|Option<|Result<", 3),
        # Go
        ("go", r"\bpackage\s+main\b|\bpackage\s+\w+", 5),
        ("go", r"\bfunc\s+\w*\s*\(", 4),
        ("go", r"\bfmt\.Print", 4),
        ("go", r":=", 3),
        ("go", r"\bmake\s*\(\[\]", 3),
        # Python
        ("python", r"^\s*def\s+\w+\s*\([^)]*\)\s*:", 5),
        ("python", r"^\s*class\s+\w+.*:\s*$", 4),
        ("python", r"^\s*import\s+\w+|^\s*from\s+\w+\s+import\b", 3),
        ("python", r"\bprint\s*\(", 2),
        ("python", r"\belif\b", 4),
        ("python", r"\bfor\s+\w+\s+in\s+range\s*\(", 4),
        ("python", r"^\s*#", 1),
        # C++
        ("cpp", r"#include\s*<iostream>|#include\s*<vector>|#include\s*<algorithm>", 6),
        ("cpp", r"\bstd::|\bcout\s*<<|\bcin\s*>>", 5),
        ("cpp", r"\busing\s+namespace\s+std\s*;", 6),
        ("cpp", r"\bvector\s*<|\bunordered_map\s*<", 4),
        ("cpp", r"\bclass\s+\w+\s*\{", 2),
        # C
        ("c", r"#include\s*<stdio\.h>|#include\s*<stdlib\.h>", 6),
        ("c", r"\bprintf\s*\(|\bscanf\s*\(", 4),
        ("c", r"\bmalloc\s*\(|\bfree\s*\(", 4),
        ("c", r"\bint\s+main\s*\(", 2),
        # TypeScript
        ("typescript", r"\binterface\s+\w+\s*\{", 5),
        ("typescript", r"\btype\s+\w+\s*=", 4),
        ("typescript", r":\s*(?:string|number|boolean|any|void|unknown)\b", 4),
        ("typescript", r"\)\s*:\s*(?:string|number|boolean|void|Promise<|Array<|\w+\[\])", 4),
        ("typescript", r"\bfunction\s+\w+\s*\(", 2),
        # JavaScript
        ("javascript", r"\bconsole\.log\s*\(", 4),
        ("javascript", r"\bconst\s+\w+\s*=|\blet\s+\w+\s*=|\bvar\s+\w+\s*=", 3),
        ("javascript", r"\bfunction\s+\w+\s*\(", 3),
        ("javascript", r"=>\s*\{?", 2),
        ("javascript", r"\brequire\s*\(|\bmodule\.exports\b", 4),
        ("javascript", r"===|!==", 2),
    ]

    for lang, pattern, weight in patterns:
        if re.search(pattern, code, re.MULTILINE):
            scores[lang] += weight

    # Disambiguate TS vs JS
    if scores["typescript"] >= 4 and scores["javascript"] > 0:
        scores["typescript"] += 1
    # Disambiguate C++ vs C
    if scores["cpp"] >= 4 and scores["c"] > 0:
        scores["cpp"] += 1

    best_lang, best_score = max(scores.items(), key=lambda item: item[1])
    if best_score == 0:
        return "python", False
    return best_lang, best_score >= 3
