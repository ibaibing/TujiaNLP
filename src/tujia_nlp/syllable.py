"""Toned IPA syllable handling: symbol expansion, word splitting, tone statistics.

Dictionary entries store a word as toned IPA such as ``a⁵⁵ji²¹``. This module
turns that into syllable shapes with integer tones, and collects how often each
shape occurs with each tone across a word list.
"""

import re
import unicodedata
from collections import Counter, defaultdict
from typing import List, Optional, Tuple
from . import tones

SUP = "⁰¹²³⁴⁵⁶⁷⁸⁹"
TONE_CHARS = set(SUP)
TONE_MAP = {c: str(i) for i, c in enumerate(SUP)}
TONE_VALUES = tuple(map(int, tones.CHAO_TONES))

_PUNCT = re.compile(r"[*，,。．、…~`'\"\s\[\]（）()／/|.]+")

# Dictionary-orthography symbols -> the phone symbols used by the recognisers.
# ɣ is left alone: it is a distinct phoneme in the 2021 dictionary, and folding it
# into k (a stop) merges two sounds that the inventory keeps apart.
DICT_EXPAND = {
    "ʦ": "ts", "ʣ": "ts", "ʨ": "tɕ", "ʥ": "tɕ", "ʧ": "tʃ", "ʤ": "tʃ",
    "ɿ": "ɨ", "ʮ": "ɨ",
    "ɔ": "o", "ə": "ɤ", "ɪ": "i", "ɘ": "ɤ", "ɜ": "ɤ", "ʌ": "ɤ", "ʊ": "u",
    "ɵ": "o", "ɶ": "a",
    "ɲ": "n", "ɳ": "n", "ɴ": "ŋ", "ɱ": "m",
    "ç": "ɕ", "ʝ": "j", "ʐ": "z", "ʑ": "z", "ʒ": "z",
    "χ": "x", "h": "x", "ɦ": "x",
    "β": "w", "ʋ": "w", "v": "w", "ɸ": "f", "θ": "s", "ð": "z",
    "ɹ": "l", "ɻ": "l", "ɽ": "l", "ɾ": "l", "r": "l", "ʀ": "l", "ʁ": "l",
    "ɬ": "l", "ɮ": "l", "ɭ": "l", "ʟ": "l",
    "ʈ": "t", "ɖ": "t", "ȶ": "t", "ɟ": "k", "ɢ": "k",
    "ʏ": "y", "ʎ": "l", "ɯ": "u",
}


_CHAO_LEVELS = "˩˨˧˦˥"
_LEVEL_TO_DIGIT = str.maketrans(_CHAO_LEVELS, "12345")
_TONE_RUN = re.compile(f"[0-9{SUP}{_CHAO_LEVELS}]+")


def parse_ipa_word(
    word: str, *, allow_unmarked: bool = False, dialect: Optional[str] = None
) -> List[Tuple[str, Optional[str]]]:
    """Split one IPA word at tone runs, preserving segmental distinctions.

    Return NFC spellings and Chao digit strings. Accept ASCII, superscript
    or Chao tone letters per syllable. Each written tone must be supported
    by :mod:`tujia_nlp.tones`. No missing or unknown tone is inferred.

    >>> parse_ipa_word("kã³⁵sɿ˨˩")
    [('kã', '35'), ('sɿ', '21')]
    >>> parse_ipa_word("la", allow_unmarked=True)
    [('la', None)]

    With ``dialect``, tones are validated against that dialect's inventory
    (see :mod:`tujia_nlp.dialects`) instead of the northern four tones, so
    e.g. ``dialect="ts"`` accepts ``²⁴``.

    Separate words and punctuation before calling. An unmarked trailing
    span can only be returned as a single unit. This function does not
    validate onsets or rhymes against the syllable inventory.
    """
    if not word:
        raise ValueError("expected a non-empty IPA word")

    def body(start: int, end: int) -> str:
        part = word[start:end]
        if not part or not part[0].isalpha():
            raise ValueError(f"expected an IPA segment at offset {start}")
        for offset, ch in enumerate(part, start):
            if not ch.isalpha() and not unicodedata.category(ch).startswith("M"):
                raise ValueError(f"unexpected {ch!r} at offset {offset}")
        return unicodedata.normalize("NFC", part)

    result: List[Tuple[str, Optional[str]]] = []
    start = 0
    for match in _TONE_RUN.finditer(word):
        shape = body(start, match.start())
        raw = match.group()
        # Avoid turning malformed mixed runs such as 3˥ into a valid 35.
        if all(ch in _CHAO_LEVELS for ch in raw):
            raw = raw.translate(_LEVEL_TO_DIGIT)
        tone = tones.normalize(raw, dialect)
        result.append((shape, tone))
        start = match.end()
    if start < len(word):
        shape = body(start, len(word))
        if not allow_unmarked:
            raise ValueError(f"missing tone on {shape!r} at offset {start}")
        result.append((shape, None))
    return result


def clean_ipa(s):
    """Drop punctuation and combining marks (except aspiration), keep base symbols."""
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(ch for ch in s if ch == "ʰ" or unicodedata.combining(ch) == 0)
    s = unicodedata.normalize("NFC", s)
    return _PUNCT.sub("", s)


def expand_symbols(shape):
    """Map dictionary-orthography symbols to recogniser symbols.

    This is a symbol-level rewrite (``ʦ`` -> ``ts``, ``ɿ`` -> ``ɨ``). It is not
    the same thing as :func:`tujia_nlp.normalize_shape`, which converts between
    the legacy and the 2021 IPA spellings (``aŋ`` -> ``ã``).
    """
    out = []
    for ch in clean_ipa(shape):
        out.append(DICT_EXPAND.get(ch, ch))
    return "".join(out)


def split_head(word):
    """Toned IPA word -> ``[(shape, tone or None), ...]``.

    ``"a⁵⁵ji²¹"`` -> ``[("a", 55), ("ji", 21)]``
    """
    out = []
    cur, tone = "", ""
    for ch in clean_ipa(word):
        if ch in TONE_CHARS:
            tone += TONE_MAP[ch]
        else:
            if tone and cur:
                out.append((expand_symbols(cur), int(tone)))
                cur, tone = "", ""
            cur += ch
    if cur:
        out.append((expand_symbols(cur), int(tone) if tone else None))
    return out


def phone_seq(shape):
    """Shape -> per-character phone sequence (matches the recogniser spike grain)."""
    return list(shape)


def tone_stats(words):
    """Collect tone usage over word forms.

    ``words`` is an iterable of toned IPA strings (or ``{"w": ...}`` entries).
    Returns ``{"shapes": {shape: {tone: count}}, "pairs": {(shape, tone): count}}``.
    """
    shapes = defaultdict(Counter)
    pairs = defaultdict(int)
    for w in words:
        form = w.get("w", "") if isinstance(w, dict) else w
        for shape, tone in split_head(form):
            if not shape or tone is None or tone not in TONE_VALUES:
                continue
            shapes[shape][tone] += 1
            pairs[(shape, tone)] += 1
    return {"shapes": dict(shapes), "pairs": dict(pairs)}
