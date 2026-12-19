"""Source-specific orthography repairs for merged-lexicon rows.

Some source lexicons wrote a pinyin-style transcription into IPA fields.  The
main offender is ``shiyong-tujiayu``: 先生们 is stored as ``po35 ga53 de21``
while the same book glosses it as ``pʰo35 ka53 te21`` (its pinyin ``p``/``g``
stand for aspirated ``pʰ`` / unaspirated ``k``, matching the bracketed IPA
elsewhere in the same source).

These helpers repair such rows *in memory* when loading a merged lexicon; the
on-disk merged file is never rewritten.
"""
from __future__ import annotations

from ..tones import to_superscript

# Source packs whose plain-letter rows are pinyin-style, not IPA.
SHIYONG = "shiyong-tujiayu"

# If any of these appear in a syllable the row is already IPA: leave it alone.
_IPA_MARKS = set("ʰɕʨʦŋɛɔɤɨɯʐȵɲɸɣʑʂɻɿʅ")

_MAP = {
    "b": "p", "p": "pʰ",
    "d": "t", "t": "tʰ",
    "g": "k", "k": "kʰ",
    "z": "ts", "c": "tsʰ",
    "j": "tɕ", "q": "tɕʰ", "x": "ɕ",
}


def _fix_syllable(s: str) -> str:
    if s.startswith("ng"):
        return "ŋ" + s[2:].replace("ê", "ɛ")
    if s:
        ch = s[0]
        if ch in _MAP:
            return _MAP[ch] + s[1:].replace("ê", "ɛ")
    return s.replace("ê", "ɛ")


def _tone_sup(tone: str) -> str:
    try:
        return to_superscript(tone)
    except ValueError:
        return str(tone)


def fix_shiyong_syls(syls, packs) -> list[str]:
    """Repair pinyin-style syllables from ``shiyong-tujiayu`` rows.

    Rows from other sources, or rows that already contain IPA-only characters,
    are returned unchanged.
    """
    if not syls or SHIYONG not in (packs or []):
        return list(syls or [])
    if any(any(ch in _IPA_MARKS for ch in s) for s in syls):
        return list(syls)
    return [_fix_syllable(s) for s in syls]


def normalize_row(row: dict) -> dict:
    """Return a copy of a merged-lexicon row with source orthography repaired."""
    packs = row.get("packs") or []
    syls = row.get("syl") or []
    fixed = fix_shiyong_syls(syls, packs)
    if fixed == list(syls):
        return row
    out = dict(row)
    tones = row.get("tone") or []
    if len(tones) == len(fixed):
        out["syl"] = fixed
        out["w_orth"] = "".join(f"{s}{_tone_sup(t)}" for s, t in zip(fixed, tones))
        norm = " ".join(f"{s}{t}" for s, t in zip(fixed, tones))
        out["w_norm"] = norm
        out["w_fold"] = norm
        out["w_ipa"] = norm
        flags = list(row.get("flags") or [])
        if "orthography-fixed" not in flags:
            flags.append("orthography-fixed")
        out["flags"] = flags
    return out
