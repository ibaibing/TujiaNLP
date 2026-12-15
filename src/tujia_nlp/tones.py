"""Tone notation conversion for Tujia.

The same four tones are written three ways in the literature and in our tools:

    Chao five-level digits   "55"  "35"  "21"  "53"
    Superscript digits       "55"  "35"  "21"  "53"   (rendered as superscripts)
    Ye tone letters          "x"   "f"   "r"   "v"

This module converts between them. The four-tone set is the default
(``dialect="north"``). Other dialects keep their own inventories; pass
``dialect="ts"``, ``"xr"``, etc. to :func:`normalize` / :func:`to_canonical`,
or see :mod:`tujia_nlp.dialects` (data from Zhou 2020).
"""

from __future__ import annotations

import re

CHAO_TONES = ("55", "35", "21", "53")

CHAO_TO_LETTER = dict(zip(CHAO_TONES, "xfrv"))
LETTER_TO_CHAO = {v: k for k, v in CHAO_TO_LETTER.items()}

_DIGIT_TO_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_SUP_TO_DIGIT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_SUP_DIGITS = frozenset("⁰¹²³⁴⁵⁶⁷⁸⁹")


def _tone_digits(tone: str) -> str:
    """Accept any 1–2 digit Chao tone, including dialect tones like ``24``/``51``."""
    t = (tone or "").strip().translate(_SUP_TO_DIGIT)
    if not re.fullmatch(r"[1-5]{1,2}", t):
        raise ValueError(f"cannot read tone {tone!r}; expected 1–2 digits in 1–5")
    return t


def to_superscript(tone: str) -> str:
    """``"35"`` -> ``"³⁵"``; dialect tones such as ``"24"`` are accepted."""
    return _tone_digits(tone).translate(_DIGIT_TO_SUP)


def from_superscript(text: str) -> str:
    """``"³⁵"`` -> ``"35"``; dialect tones such as ``"²⁴"`` are accepted."""
    return _tone_digits(text)


def to_letter(tone: str) -> str:
    """``"35"`` -> ``"f"``."""
    _check(tone)
    return CHAO_TO_LETTER[tone]


def from_letter(letter: str) -> str:
    """``"f"`` -> ``"35"``."""
    try:
        return LETTER_TO_CHAO[letter]
    except KeyError:
        raise ValueError(
            f"unknown tone letter {letter!r}; expected one of {''.join(LETTER_TO_CHAO)}"
        ) from None


def normalize(tone: str, dialect: str | None = None) -> str:
    """Accept ``"35"``, ``"³⁵"`` or ``"f"`` and return ``"35"``.

    With ``dialect``, validate against that dialect's inventory and preserve the
    dialect tone instead of forcing the four-tone set.
    """
    if dialect is not None:
        from .dialects import normalize as _normalize

        return _normalize(tone, dialect)
    if tone in CHAO_TO_LETTER:
        return tone
    if tone in LETTER_TO_CHAO:
        return LETTER_TO_CHAO[tone]
    if all(ch in _SUP_DIGITS for ch in tone) or re.fullmatch(r"[1-5]{1,2}", tone or ""):
        digits = from_superscript(tone)
        # The default inventory is the northern four tones. Dialect tones such as
        # ²⁴ are only valid when a dialect is given, so they must not slip through.
        _check(digits)
        return digits
    raise ValueError(
        f"cannot read tone {tone!r}; expected one of {CHAO_TONES}, "
        f"their superscript forms, or {'/'.join(LETTER_TO_CHAO)}"
    )


def to_canonical(tone: str, dialect: str = "north") -> str:
    """Map a dialect tone to the four-tone set when the mapping is clear."""
    from .dialects import to_canonical as _to_canonical

    return _to_canonical(tone, dialect)


def inventory(dialect: str = "north") -> tuple[str, ...]:
    """Tone inventory of a dialect, e.g. ``("55", "24", "21", "51")`` for TS."""
    from .dialects import inventory as _inventory

    return _inventory(dialect)


def _check(tone: str) -> None:
    if tone not in CHAO_TO_LETTER:
        raise ValueError(
            f"unknown tone {tone!r}; expected one of {', '.join(CHAO_TONES)}"
        )
