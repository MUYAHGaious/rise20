"""Initials shown inside a board circle (PRD §7.1: 'a documented rule').

Rule:
1. Split the display name into words on whitespace. Drop words with no letters
   (emoji, symbols).
2. Drop lower-case name particles ("de", "van", "al", ...) when at least two
   other words remain.
3. Two or more words: first letter of the first word + first letter of the last.
4. One word: if hyphenated, first letter of the first and last parts.
   Otherwise the first two letters, or just one for scripts without upper and
   lower case (for example Chinese).
5. Letters are whole user-perceived characters, so accents and combining
   marks stay with their letter. Result is upper-case and NFC-normalised.
6. Nothing usable gives "?".
"""

import unicodedata
from typing import Final

import regex

_PARTICLES: Final = frozenset(
    {
        "al", "bin", "bint", "da", "das", "de", "del", "della", "der", "des", "di",
        "do", "dos", "du", "el", "ibn", "la", "le", "st", "ten", "ter", "van", "von", "y",
    }
)  # fmt: skip

_GRAPHEME: Final = regex.compile(r"\X")


def _letters(word: str) -> list[str]:
    """Graphemes of a word that start with a letter."""
    return [g for g in _GRAPHEME.findall(word) if unicodedata.category(g[0]).startswith("L")]


def _is_cased(grapheme: str) -> bool:
    return grapheme.upper() != grapheme.lower()


def initials(display_name: str) -> str:
    words = [w for w in unicodedata.normalize("NFC", display_name).split() if _letters(w)]
    if not words:
        return "?"

    without_particles = [w for w in words if w not in _PARTICLES]
    if len(without_particles) >= 2:
        words = without_particles

    if len(words) >= 2:
        picked = [_letters(words[0])[0], _letters(words[-1])[0]]
    else:
        parts = [p for p in words[0].split("-") if _letters(p)]
        if len(parts) >= 2:
            picked = [_letters(parts[0])[0], _letters(parts[-1])[0]]
        else:
            letters = _letters(words[0])
            picked = letters[:2] if _is_cased(letters[0]) else letters[:1]

    return unicodedata.normalize("NFC", "".join(picked).upper())
