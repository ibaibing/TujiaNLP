"""bizic dictionary.json.gz -> lexicon rows projection.

Read-only adapter for the upstream Bizic Dictionary (``luggroo/bizic-dictionary``
/ tujia.biz). It reads the original ``words[]`` structure and projects it into
the shared lexicon row shape (``w`` / ``g`` / ``pos`` / ``pg`` / ``source`` /
``variety``); it never rewrites upstream data.

Rules (shared by the offline exporter and the online Space reader):
  - keep northern and southern words; drop 未标明 and mixed north/south rows
  - prefer the source/editorial IPA notation, fall back to a derived one;
    take the first variant (split on ``~`` / ``/`` / ``,`` / ``;``), strip
    dashes and parentheses
  - northern words: infer the tone system from the tone values
    (24/51 -> ts, 33/54/31 -> xr, else north) and normalise to the northern
    four-tone set via :mod:`tujia_nlp.dialects`
  - southern words: keep the original tone values (cb/cj have no southern ->
    northern canonical map, and upstream deliberately keeps them separate);
    downstream matches southern rows by shape only
  - fold ȵ/ɲ -> n and ɡ -> g; sort by source count and dedupe by ``w``
    (first occurrence wins)

No network I/O happens here: callers fetch or read bytes themselves and pass
them to :func:`parse_dictionary`.
"""
from __future__ import annotations

import gzip
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from ..dialects import get as get_dialect
from ..dialects import inventory as dialect_inventory
from ..syllable import split_head
from ..tones import CHAO_TONES, to_superscript

NORTH = set(CHAO_TONES)
TS_EXTRA = set(dialect_inventory("ts")) - NORTH   # {"24", "51"}
XR_EXTRA = set(dialect_inventory("xr")) - NORTH   # {"33", "54", "31"}
# 南部（cb/cj）保留原调，不套北部四调；只校验是否在南部调类清单内。
SOUTH_TONES = set(dialect_inventory("cb")) | set(dialect_inventory("cj"))
SHAPE_FOLD = str.maketrans({"ȵ": "n", "ɲ": "n", "ɡ": "g"})

_VARIANT_SPLIT = re.compile(r"[~/,，;；]")
_PAREN = re.compile(r"[()（）]")
_ASCII_DIGIT = re.compile(r"[0-9]")

ALLOWED_SCOPES = ("北部", "南部")


def scope_dialect(word: dict) -> str | None:
    """Return 北部 / 南部; 未标明 and mixed north/south rows return None."""
    ds = word.get("dialects")
    if ds:
        ds = list(ds)
        if ds == ["北部"]:
            return "北部"
        if ds == ["南部"]:
            return "南部"
        return None
    d = word.get("dialect")
    return d if d in ALLOWED_SCOPES else None


def pick_ipa(word: dict) -> str:
    options = [
        n for n in ((word.get("notations") or {}).get("ipa") or [])
        if (n.get("text") or "").strip()
    ]
    for n in options:
        if n.get("method") != "derived":
            return n["text"].strip()
    return options[0]["text"].strip() if options else ""


def clean_ipa_text(text: str) -> str:
    """Take the first variant, drop parentheses and affix dashes."""
    t = _VARIANT_SPLIT.split(text, 1)[0]
    t = _PAREN.sub("", t)
    t = t.replace("-", "")
    return re.sub(r"\s+", " ", t).strip()


def valid_shape(shape: str) -> bool:
    if not shape:
        return False
    for ch in shape:
        if ch == "ʰ" or ch.isalpha() or unicodedata.combining(ch):
            continue
        return False
    return True


def infer_system(tone_set: set[str]) -> str:
    """Infer the tone system from tone values (northern rows only)."""
    if tone_set & TS_EXTRA:
        return "ts"
    if tone_set & XR_EXTRA:
        return "xr"
    return "north"


def canonical_tone(tone: str, code: str) -> str | None:
    """Normalise a northern tone value to the four-tone set; None if unmapped."""
    system = get_dialect(code)
    if tone not in system.tones:
        return None
    mapped = system.canonical_map.get(tone, tone)
    if mapped in NORTH:
        return mapped
    # 自由变体（xr 的 33～35、54～53）：从 variants 里找通用四调形式。
    for forms in system.variants.values():
        if mapped in forms:
            for form in forms:
                if form in NORTH:
                    return form
    return None


def row_from_word(word: dict, scope: str):
    """Word entry -> (row, code, tone_map) or (None, reason)."""
    ipa = pick_ipa(word)
    if not ipa:
        return None, "no_ipa"
    text = clean_ipa_text(ipa)
    if _ASCII_DIGIT.search(text):
        return None, "ascii_digit"
    syls = split_head(text)
    if not syls:
        return None, "no_syllable"
    if any(tone is None for _, tone in syls):
        return None, "no_tone"

    out = []
    mapping = []
    if scope == "南部":
        # 南部调类不归入北部四调：原样保留，交给下游按形状匹配。
        for shape, tone in syls:
            shape = shape.translate(SHAPE_FOLD)
            if not valid_shape(shape):
                return None, "bad_shape"
            t = str(tone)
            if t not in SOUTH_TONES:
                return None, "unmapped_tone"
            out.append(shape + to_superscript(t))
            mapping.append((t, t))
        row = {
            "w": " ".join(out),
            "g": (word.get("zh") or "").strip(),
            "pos": (word.get("pos") or "").strip(),
            "pg": word.get("id", ""),
            "source": "bizic",
            "variety": "南部",
        }
        return row, "south", mapping

    code = infer_system({str(tone) for _, tone in syls})
    for shape, tone in syls:
        shape = shape.translate(SHAPE_FOLD)
        if not valid_shape(shape):
            return None, "bad_shape"
        ct = canonical_tone(str(tone), code)
        if ct is None:
            return None, "unmapped_tone"
        out.append(shape + to_superscript(ct))
        mapping.append((str(tone), ct))
    row = {
        "w": " ".join(out),
        "g": (word.get("zh") or "").strip(),
        "pos": (word.get("pos") or "").strip(),
        "pg": word.get("id", ""),
        "source": "bizic",
        "variety": "北部",
    }
    return row, code, mapping


def _n_sources(word: dict) -> int:
    atts = word.get("attestations") or []
    srcs = {a.get("source") for a in atts if a.get("source")}
    if srcs:
        return len(srcs)
    return len(word.get("sourceIds") or [])


def parse_dictionary(raw: bytes) -> tuple[list[dict], dict]:
    """dictionary.json.gz bytes -> (rows, stats)."""
    payload = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    data = json.loads(payload.decode("utf-8"))
    words = data.get("words") or []

    skipped: Counter = Counter()
    systems: Counter = Counter()
    tone_map: Counter = Counter()
    parsed = []
    counts = Counter()

    for idx, word in enumerate(words):
        scope = scope_dialect(word)
        if scope is None:
            counts["not_in_scope"] += 1
            continue
        counts["south" if scope == "南部" else "north"] += 1
        result = row_from_word(word, scope)
        if result[0] is None:
            skipped[result[1]] += 1
            continue
        row, code, mapping = result
        systems[code] += 1
        for src_t, dst_t in mapping:
            if src_t != dst_t:
                tone_map[f"{src_t}→{dst_t}"] += 1
        parsed.append((_n_sources(word), len(word.get("attestations") or []), idx, row))

    # 来源多的优先；同名时先到先得（index 以 w 去重）。
    parsed.sort(key=lambda item: (-item[0], -item[1], item[2]))
    rows, seen = [], set()
    dup = 0
    for _, _, _, row in parsed:
        if row["w"] in seen:
            dup += 1
            continue
        seen.add(row["w"])
        rows.append(row)

    stats = {
        "input_words": len(words),
        "north": counts["north"],
        "south": counts["south"],
        "not_in_scope": counts["not_in_scope"],
        "skipped": {k: v for k, v in skipped.items() if v},
        "parsed": len(parsed),
        "duplicates": dup,
        "rows": len(rows),
        "tone_systems": dict(systems),
        "tone_map": dict(tone_map),
    }
    return rows, stats


def read_dictionary(path) -> tuple[list[dict], dict]:
    """Read a local ``dictionary.json`` / ``.json.gz`` and project it."""
    return parse_dictionary(Path(path).expanduser().read_bytes())


__all__ = [
    "ALLOWED_SCOPES",
    "NORTH",
    "SHAPE_FOLD",
    "SOUTH_TONES",
    "TS_EXTRA",
    "XR_EXTRA",
    "canonical_tone",
    "clean_ipa_text",
    "infer_system",
    "parse_dictionary",
    "pick_ipa",
    "read_dictionary",
    "row_from_word",
    "scope_dialect",
    "valid_shape",
]
