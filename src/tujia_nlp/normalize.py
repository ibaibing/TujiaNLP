"""Unified input/output normalisation for Tujia language tools.

This module is deliberately split into two layers:

* **orthographic normalisation** (:func:`normalize_ipa`) only changes how a
  symbol is written -- ``ph/th/kh/tsh/tɕh`` become ``pʰ/tʰ/kʰ/tsʰ/tɕʰ``,
  ASCII tone digits become superscripts, split onsets are joined, and known
  symbol variants such as ``ʦ``/``ȵ`` are folded.  It never maps a tone value
  to another dialect or rewrites a point's word form.
* **input preparation** (:func:`prepare_input`) detects whether a user query
  is IPA, Ye romanisation, Chinese, or a Chinese homophone, and returns the
  canonical form plus any ambiguous candidates.  Dialect/point metadata is
  passed through untouched; the normaliser never guesses a point.

Default behaviour is *tone- and dialect-preserving*: ``keep_tone=True`` keeps
every tone value as written (including southern values such as ``33`` / ``13``
/ ``24``), and ``point`` is metadata only.  Set ``keep_tone=False`` only for
temporary comparison/evaluation, never when writing training data.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable, Mapping

from . import dialects, tones, ye

TONE_CHARS = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_ASCII_TO_SUP = str.maketrans("0123456789", TONE_CHARS)
_SUP_TO_ASCII = str.maketrans(TONE_CHARS, "0123456789")

# Orthographic aspiration spellings from OCR / Latin-influenced transcriptions.
_ASPIRATION_RE = re.compile(r"(tɕ|tʂ|tʃ|ts|[ptk])h")
# Symbol variants that do not encode a phonemic contrast in our materials.
_SYMBOL_MAP = {
    "ʦ": "ts",
    "ʣ": "dz",
    "ʨ": "tɕ",
    "ʥ": "dʑ",
    "ʧ": "tʃ",
    "ʤ": "dʒ",
    "ȵ": "ɲ",
}

_VOWEL_BASES = set("aeiouyɑæʌɒɤəɛɔɯɨʉɿʅøœɐɪʊɘɜɵɶ")
_EDGE_PUNCT = "，。！？、；：,.!?;:()（）[]【】{}…—-\"'“”‘’"

# Two-digit Chao tones (ASCII or superscript 1-5) immediately after a letter.
_CHAO_SUP = "¹²³⁴⁵"
_TONE_SEQ_RE = re.compile(
    rf"(?<=[^\W\d_])([1-5]{{2}}|[{_CHAO_SUP}]{{2}})(?![0-9{TONE_CHARS}])"
)
# Two-digit ASCII tones after a letter -- used only to recognise IPA-like runs.
_ASCII_TONE_RE = re.compile(r"(?<=[^\W\d_])[1-5]{2}(?![0-9])")
_IPA_MARKERS = set(
    "ɐɑɒæɓʙβɔɕçðɖɗəɘɚɛɜɞɟɡɢɣɤɥɦɧɨɪʝɯɰŋɲɳɴɵøɹɻɽɾʀʁʂʃʈʐʑʒʔʡʕʢʰʲʷˠˤȵʦʨʧ"
) | set(TONE_CHARS)
_ZH_RE = re.compile(r"[\u4e00-\u9fff]")


@dataclass(frozen=True)
class NormalizedInput:
    """Result of :func:`prepare_input`.

    ``point`` / ``dialect`` are carried through, not inferred.  ``changes``
    records only orthographic edits (never tone-value rewrites).
    """

    raw: str
    normalized: str
    input_type: str
    dialect: str | None = None
    point: str | None = None
    changes: tuple[str, ...] = ()
    candidates: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "raw": self.raw,
            "normalized": self.normalized,
            "input_type": self.input_type,
            "dialect": self.dialect,
            "point": self.point,
            "changes": list(self.changes),
            "candidates": list(self.candidates),
            "notes": list(self.notes),
        }


def _peel(token: str) -> tuple[str, str, str]:
    i, j = 0, len(token)
    while i < j and token[i] in _EDGE_PUNCT:
        i += 1
    while j > i and token[j - 1] in _EDGE_PUNCT:
        j -= 1
    return token[:i], token[i:j], token[j:]


def _has_vowel(token: str) -> bool:
    for ch in token:
        if ch in TONE_CHARS or ch.isdigit():
            continue
        base = unicodedata.normalize("NFD", ch)[0]
        if base in _VOWEL_BASES:
            return True
    return False


def _is_tone_only(token: str) -> bool:
    return bool(token) and all(ch in TONE_CHARS or ch.isdigit() for ch in token)


def _clean_symbols(text: str, changes: set[str]) -> str:
    out = unicodedata.normalize("NFC", text)
    if out != text:
        changes.add("unicode_nfc")
    # Fold symbol ligatures first so ʨh/ʦh are seen as tɕh/tsh by the
    # aspiration pass below.
    fixed = "".join(_SYMBOL_MAP.get(ch, ch) for ch in out)
    if fixed != out:
        changes.add("symbol_variants")
    out = fixed
    fixed = _ASPIRATION_RE.sub(lambda m: m.group(1) + "ʰ", out)
    if fixed != out:
        changes.add("aspiration")
    return fixed


def _format_tones(
    text: str,
    *,
    dialect: str | None,
    keep_tone: bool,
    tone_style: str,
    validate_tone: bool,
    changes: set[str],
) -> str:
    if tone_style not in ("sup", "ascii"):
        raise ValueError("tone_style must be 'sup' or 'ascii'")

    def repl(match: re.Match) -> str:
        raw = match.group(1)
        digits = raw.translate(_SUP_TO_ASCII)
        if validate_tone:
            if dialect:
                dialects.normalize(digits, dialect)
            else:
                tones.normalize(digits)
        if not keep_tone:
            changes.add("tone_removed")
            return ""
        want = tones.to_superscript(digits) if tone_style == "sup" else digits
        if want != raw:
            changes.add("tone_notation")
        return want

    return _TONE_SEQ_RE.sub(repl, text)


def _join_split_onsets(text: str, changes: set[str]) -> str:
    """Attach whitespace-split onsets (``kʰ a⁵⁵``) and standalone tones (``ka ⁵⁵``)."""
    tokens = text.split()
    parsed = []
    for tok in tokens:
        pre, core, suf = _peel(tok)
        parsed.append([pre, core, suf])
    merged: list[list[str]] = []
    for pre, core, suf in parsed:
        if (merged and not merged[-1][2] and not pre and merged[-1][1] and core):
            prev = merged[-1][1]
            if _is_tone_only(core):
                merged[-1][1] = prev + core
                merged[-1][2] = suf
                changes.add("spacing")
                continue
            if not _has_vowel(prev) and _has_vowel(core):
                merged[-1][1] = prev + core
                merged[-1][2] = suf
                changes.add("spacing")
                continue
        merged.append([pre, core, suf])
    return " ".join(pre + core + suf for pre, core, suf in merged if pre or core or suf)


def _normalize_ipa_with_changes(
    text: str,
    *,
    dialect: str | None = None,
    keep_tone: bool = True,
    tone_style: str = "sup",
    validate_tone: bool = False,
) -> tuple[str, set[str]]:
    raw = str(text or "")
    changes: set[str] = set()
    if not raw.strip():
        return raw, changes
    out = _clean_symbols(raw, changes)
    out = _format_tones(
        out,
        dialect=dialect,
        keep_tone=keep_tone,
        tone_style=tone_style,
        validate_tone=validate_tone,
        changes=changes,
    )
    out = _join_split_onsets(out, changes)
    return out, changes


def normalize_ipa(
    text: str,
    *,
    dialect: str | None = None,
    point: str | None = None,
    keep_tone: bool = True,
    tone_style: str = "sup",
    validate_tone: bool = False,
) -> str:
    """Normalise the *orthography* of an IPA string.

    ``dialect`` / ``point`` are preserved as context: tone values are never
    rewritten to another dialect.  With ``validate_tone=True`` each tone is
    checked against ``dialect`` (or the northern four-tone set when omitted).
    Use ``keep_tone=False`` only for temporary comparison/evaluation.
    """
    if dialect:
        dialects.get(dialect)  # validate code, but never change tone values
    return _normalize_ipa_with_changes(
        text,
        dialect=dialect,
        keep_tone=keep_tone,
        tone_style=tone_style,
        validate_tone=validate_tone,
    )[0]


def _has_ipa_markers(text: str) -> bool:
    if any(ch in _IPA_MARKERS for ch in text):
        return True
    if _ASCII_TONE_RE.search(text):
        return True
    # Latin-style aspiration with tone digits, e.g. kha55 tsha55
    if re.search(r"(?:tsh|tɕh|tʂh|tʃh|ph|th|kh)[A-Za-zɐ-ʯ]*[1-5]{2}\b", text):
        return True
    return False


def _ye_tokens(text: str) -> list[tuple[str, str, str]]:
    out = []
    for tok in text.split():
        pre, core, suf = _peel(tok)
        if core:
            out.append((pre, core, suf))
    return out


def _convert_ye_token(core: str, dialect: str) -> str | None:
    try:
        return ye.to_ipa(core, dialect=dialect)
    except (ValueError, KeyError):
        return None


def _looks_like_ye(text: str, dialect: str | None) -> bool:
    tokens = _ye_tokens(text)
    if not tokens:
        return False
    # Require a Ye-specific cue: a final tone letter, or hx-/hh- spelling.
    cues = False
    for _, core, _ in tokens:
        if re.search(r"[xfrv]$", core) or core.startswith(("hx", "hh")):
            cues = True
            break
    if not cues:
        return False
    converted = sum(
        1 for _, core, _ in tokens
        if _convert_ye_token(core, dialect or "north") is not None
    )
    return converted > 0


def detect_input_type(text: str, *, dialect: str | None = None) -> str:
    """Classify input as ``ipa`` / ``ye`` / ``zh`` / ``mixed`` / ``empty`` / ``unknown``."""
    raw = str(text or "")
    if not raw.strip():
        return "empty"
    has_zh = bool(_ZH_RE.search(raw))
    if has_zh:
        return "mixed" if _has_ipa_markers(raw) else "zh"
    if _has_ipa_markers(raw):
        return "ipa"
    if _looks_like_ye(raw, dialect):
        return "ye"
    return "unknown"


def _normalize_ye(
    text: str,
    *,
    dialect: str | None,
    keep_tone: bool,
    tone_style: str,
) -> tuple[str, list[str], list[str]]:
    changes = {"ye_to_ipa"}
    notes: list[str] = []
    converted_tokens: list[str] = []
    failed = False
    for tok in text.split():
        pre, core, suf = _peel(tok)
        if not core:
            converted_tokens.append(tok)
            continue
        ipa = _convert_ye_token(core, dialect or "north")
        if ipa is None:
            failed = True
            notes.append(f"ye_unconverted:{core}")
            converted_tokens.append(tok)
            continue
        # to_ipa renders tones as ASCII; run through normalize_ipa for style.
        ipa = normalize_ipa(
            ipa,
            dialect=dialect,
            keep_tone=keep_tone,
            tone_style=tone_style,
        )
        converted_tokens.append(pre + ipa + suf)
    if failed:
        notes.append("ye_partial_conversion")
    return " ".join(converted_tokens), sorted(changes), notes


def _normalize_mixed_tokens(
    text: str,
    *,
    dialect: str | None,
    keep_tone: bool,
    tone_style: str,
) -> tuple[str, list[str]]:
    changes: set[str] = set()
    out_tokens = []
    for tok in text.split():
        pre, core, suf = _peel(tok)
        if core and _has_ipa_markers(core):
            norm, chg = _normalize_ipa_with_changes(
                core,
                dialect=dialect,
                keep_tone=keep_tone,
                tone_style=tone_style,
            )
            out_tokens.append(pre + norm + suf)
            changes.update(chg)
        else:
            out_tokens.append(tok)
    return " ".join(out_tokens), sorted(changes)


def _homophone_candidates(
    text: str,
    homophone_map: Mapping[str, str | Iterable[str]],
) -> list[str]:
    key = text.strip()
    if not key:
        return []
    value = homophone_map.get(key)
    if value is None:
        # Try stripping surrounding punctuation / whitespace.
        stripped = key.strip(_EDGE_PUNCT + " \t\r\n")
        value = homophone_map.get(stripped)
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def prepare_input(
    text: str,
    *,
    dialect: str | None = None,
    point: str | None = None,
    homophone_map: Mapping[str, str | Iterable[str]] | None = None,
    keep_tone: bool = True,
    tone_style: str = "sup",
    validate_tone: bool = False,
) -> NormalizedInput:
    """Detect and normalise a user input before it reaches a model/retriever.

    * IPA: orthographic normalisation only.
    * Ye: converted via :func:`tujia_nlp.ye.to_ipa`, then orthographically
      normalised; tone values are preserved.
    * Chinese homophone: optional ``homophone_map`` gives candidate IPA
      strings (no dictionary is bundled here).  Ambiguous input returns all
      candidates instead of silently choosing one.
    * Plain Chinese / mixed prompts: left intact except for IPA-looking spans;
      the original wording is never rewritten.
    * ``point`` / ``dialect`` are passed through as metadata.
    """
    raw = str(text or "")
    if dialect:
        dialect = dialects.get(dialect).code
    kind = detect_input_type(raw, dialect=dialect)
    changes: list[str] = []
    candidates: list[str] = []
    notes: list[str] = []

    if kind == "empty":
        return NormalizedInput(raw=raw, normalized="", input_type=kind,
                               dialect=dialect, point=point)
    if kind == "ipa":
        norm, chg = _normalize_ipa_with_changes(
            raw,
            dialect=dialect,
            keep_tone=keep_tone,
            tone_style=tone_style,
            validate_tone=validate_tone,
        )
        return NormalizedInput(
            raw=raw,
            normalized=norm,
            input_type=kind,
            dialect=dialect,
            point=point,
            changes=tuple(sorted(chg)),
        )
    if kind == "ye":
        norm, chg, ye_notes = _normalize_ye(
            raw, dialect=dialect, keep_tone=keep_tone, tone_style=tone_style
        )
        return NormalizedInput(
            raw=raw,
            normalized=norm,
            input_type=kind,
            dialect=dialect,
            point=point,
            changes=tuple(sorted(chg)),
            notes=tuple(ye_notes),
        )
    if kind == "mixed":
        norm, chg = _normalize_mixed_tokens(
            raw, dialect=dialect, keep_tone=keep_tone, tone_style=tone_style
        )
        return NormalizedInput(
            raw=raw,
            normalized=norm,
            input_type=kind,
            dialect=dialect,
            point=point,
            changes=tuple(sorted(chg)),
        )
    # Chinese or unknown text.  Optionally resolve a Chinese homophone map.
    if homophone_map:
        cands = _homophone_candidates(raw, homophone_map)
        if cands:
            for cand in cands:
                norm = normalize_ipa(
                    cand,
                    dialect=dialect,
                    keep_tone=keep_tone,
                    tone_style=tone_style,
                )
                if norm not in candidates:
                    candidates.append(norm)
            notes.append("homophone_candidates")
            return NormalizedInput(
                raw=raw,
                normalized=candidates[0],
                input_type="hanzi_homophone",
                dialect=dialect,
                point=point,
                changes=("homophone_from_map",),
                candidates=tuple(candidates),
                notes=tuple(notes),
            )
    return NormalizedInput(
        raw=raw,
        normalized=raw.strip(),
        input_type=kind,
        dialect=dialect,
        point=point,
        notes=(("no_homophone_map",) if (kind == "zh" and homophone_map is None) else ()),
    )


__all__ = [
    "NormalizedInput",
    "detect_input_type",
    "normalize_ipa",
    "prepare_input",
]
