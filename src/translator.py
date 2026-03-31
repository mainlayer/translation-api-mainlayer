"""
Mock translator engine.

In a production deployment this module would call a real translation backend
(e.g. DeepL, Google Cloud Translation, LibreTranslate, or a self-hosted model).
For this demo it returns clearly labelled placeholder output so that the API
surface, billing, and Mainlayer integration can all be exercised without an
external dependency.
"""
from __future__ import annotations

import hashlib
import random
import re

from .languages import SUPPORTED_LANGUAGES, SCRIPT_HINTS, get_language_name, is_supported


class UnsupportedLanguageError(ValueError):
    """Raised when a requested language code is not supported."""


class TranslatorError(RuntimeError):
    """Raised for internal translation failures."""


# ---------------------------------------------------------------------------
# Language detection helpers
# ---------------------------------------------------------------------------

def _script_of(text: str) -> str | None:
    """
    Identify the dominant Unicode script block in the text.
    Returns a key into SCRIPT_HINTS or None if undetermined.
    """
    counts: dict[str, int] = {script: 0 for script in SCRIPT_HINTS}

    for ch in text:
        cp = ord(ch)
        if 0x0600 <= cp <= 0x06FF or 0x0750 <= cp <= 0x077F:
            counts["arabic"] += 1
        elif 0x0400 <= cp <= 0x04FF:
            counts["cyrillic"] += 1
        elif 0x0900 <= cp <= 0x097F:
            counts["devanagari"] += 1
        elif 0x4E00 <= cp <= 0x9FFF or 0x3000 <= cp <= 0x303F:
            counts["han"] += 1
        elif 0xAC00 <= cp <= 0xD7AF or 0x1100 <= cp <= 0x11FF:
            counts["hangul"] += 1
        elif 0x0590 <= cp <= 0x05FF:
            counts["hebrew"] += 1
        elif 0x0E00 <= cp <= 0x0E7F:
            counts["thai"] += 1
        elif 0x10A0 <= cp <= 0x10FF:
            counts["georgian"] += 1
        elif 0x0530 <= cp <= 0x058F:
            counts["armenian"] += 1
        elif 0x0370 <= cp <= 0x03FF:
            counts["greek"] += 1
        elif 0x0980 <= cp <= 0x09FF:
            counts["bengali"] += 1
        elif 0x0A80 <= cp <= 0x0AFF:
            counts["gujarati"] += 1
        elif 0x0C80 <= cp <= 0x0CFF:
            counts["kannada"] += 1
        elif 0x0D00 <= cp <= 0x0D7F:
            counts["malayalam"] += 1
        elif 0x0A00 <= cp <= 0x0A7F:
            counts["punjabi"] += 1
        elif 0x0B80 <= cp <= 0x0BFF:
            counts["tamil"] += 1
        elif 0x0C00 <= cp <= 0x0C7F:
            counts["telugu"] += 1
        elif 0x1780 <= cp <= 0x17FF:
            counts["khmer"] += 1
        elif 0x0E80 <= cp <= 0x0EFF:
            counts["lao"] += 1
        elif 0x1200 <= cp <= 0x137F:
            counts["ethiopic"] += 1
        elif ch.isalpha() and ch.isascii():
            counts["latin"] += 1

    best = max(counts, key=lambda k: counts[k])
    return best if counts[best] > 0 else None


def _latin_lang_hint(text: str) -> str:
    """
    Cheap frequency-based heuristic for common Latin-script languages.
    Checks for high-frequency function words as a proxy for the language.
    """
    lowered = text.lower()
    scores: dict[str, int] = {}

    patterns = {
        "en": [r"\bthe\b", r"\band\b", r"\bof\b", r"\bto\b", r"\ba\b", r"\bis\b"],
        "es": [r"\bel\b", r"\bla\b", r"\bde\b", r"\bque\b", r"\ben\b", r"\by\b"],
        "fr": [r"\ble\b", r"\bla\b", r"\bde\b", r"\bet\b", r"\bun\b", r"\best\b"],
        "de": [r"\bder\b", r"\bdie\b", r"\bdas\b", r"\bund\b", r"\bist\b", r"\bin\b"],
        "it": [r"\bil\b", r"\bla\b", r"\bdi\b", r"\be\b", r"\bin\b", r"\bè\b"],
        "pt": [r"\bo\b", r"\ba\b", r"\bde\b", r"\be\b", r"\bum\b", r"\bé\b"],
        "nl": [r"\bde\b", r"\bhet\b", r"\been\b", r"\ben\b", r"\bvan\b", r"\bin\b"],
        "sv": [r"\boch\b", r"\batt\b", r"\bav\b", r"\bi\b", r"\bär\b", r"\bden\b"],
        "pl": [r"\bw\b", r"\bz\b", r"\bna\b", r"\bdo\b", r"\bnie\b", r"\bjest\b"],
        "tr": [r"\bve\b", r"\bbu\b", r"\bbir\b", r"\bda\b", r"\bde\b", r"\bbu\b"],
    }

    for lang, pats in patterns.items():
        scores[lang] = sum(len(re.findall(p, lowered)) for p in pats)

    if not scores or max(scores.values()) == 0:
        return "en"
    return max(scores, key=lambda k: scores[k])


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def detect_language(text: str) -> dict[str, object]:
    """
    Detect the most likely language of *text*.

    Returns a dict with keys:
        detected   – BCP-47 code of the most likely language
        confidence – float in [0, 1]
        candidates – list of {code, confidence} dicts for alternatives
    """
    script = _script_of(text)
    candidates: list[tuple[str, float]] = []

    if script and script != "latin":
        langs = SCRIPT_HINTS.get(script, [])
        if langs:
            # Assign descending confidence to each candidate in the script group
            base = 0.90
            step = 0.05
            for i, code in enumerate(langs[:5]):
                conf = max(base - i * step, 0.30)
                # Add a tiny deterministic jitter so repeated calls are stable
                jitter = (int(hashlib.md5(text[:20].encode()).hexdigest(), 16) % 100) / 10000
                candidates.append((code, min(conf + jitter, 0.99)))
    else:
        # Latin or unknown — use word heuristic
        best_latin = _latin_lang_hint(text)
        candidates.append((best_latin, 0.85))
        # Add a few generic Latin alternatives
        for alt in ["en", "es", "fr", "de", "pt"]:
            if alt != best_latin:
                candidates.append((alt, round(random.uniform(0.10, 0.30), 2)))

    if not candidates:
        candidates = [("en", 0.50)]

    # Sort descending by confidence
    candidates.sort(key=lambda t: t[1], reverse=True)
    detected_code, detected_conf = candidates[0]

    return {
        "detected": detected_code,
        "confidence": round(detected_conf, 4),
        "candidates": [
            {"code": c, "confidence": round(conf, 4)}
            for c, conf in candidates[1:4]
        ],
    }


def translate(text: str, source_lang: str, target_lang: str) -> str:
    """
    Translate *text* from *source_lang* to *target_lang*.

    In this demo implementation the function returns a labelled placeholder
    that makes it obvious a mock was used, while keeping the full API contract
    exercisable end-to-end.

    Raises:
        UnsupportedLanguageError: if either language code is not supported.
        TranslatorError: for any internal failure.
    """
    if not is_supported(source_lang):
        raise UnsupportedLanguageError(
            f"Source language '{source_lang}' is not supported. "
            "Call GET /languages for the full list."
        )
    if not is_supported(target_lang):
        raise UnsupportedLanguageError(
            f"Target language '{target_lang}' is not supported. "
            "Call GET /languages for the full list."
        )

    if source_lang == target_lang:
        return text

    source_name = get_language_name(source_lang) or source_lang
    target_name = get_language_name(target_lang) or target_lang

    # Mock output: clearly labelled so demo users know this is a placeholder.
    return (
        f"[{target_name} translation of {source_name} input] {text}"
    )


def translate_batch(
    items: list[dict[str, str]],
) -> list[dict[str, object]]:
    """
    Translate a list of items.

    Each item must be a dict with keys: text, source_lang, target_lang.
    Returns a list of dicts with keys: translated_text, error (optional).

    Raises:
        UnsupportedLanguageError: propagated from translate() for the first
        invalid language encountered.
    """
    results: list[dict[str, object]] = []
    for item in items:
        try:
            translated = translate(
                text=item["text"],
                source_lang=item["source_lang"],
                target_lang=item["target_lang"],
            )
            results.append({"translated_text": translated, "error": None})
        except UnsupportedLanguageError as exc:
            results.append({"translated_text": "", "error": str(exc)})
    return results
