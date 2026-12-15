"""Dialect-aware tone systems for Tujia.

Data source: Zhou, Yulou (2020), *Proto-Bizic: A Study of Tujia Historical
Phonology*, Table 5-1 and Section 5.2.

Design rules:
- Each dialect keeps its own tone inventory. ``normalize`` never forces a tone
  into the four-tone northern set.
- ``to_canonical`` is a *partial, lossy* mapping used only for cross-dialect
  comparison. Unmapped tones are returned unchanged.
- ``from_canonical`` goes the other way, for rendering Ye/IPA in a dialect.
- Free variants are listed in ``variants``; they are surface forms, not extra
  phonemes.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

_LETTER_TO_CHAO = {"x": "55", "f": "35", "r": "21", "v": "53"}
_SUP_TO_DIGIT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


@dataclass(frozen=True)
class ToneSystem:
    code: str
    label: str
    family: str  # "north" | "south"
    tones: tuple[str, ...]
    canonical_map: Mapping[str, str]
    variants: Mapping[str, tuple[str, ...]]
    packs: tuple[str, ...] = ()
    source: str = "Zhou 2020"


# Table 5-1, plus the Southern description in Section 5.1.
DIALECTS: dict[str, ToneSystem] = {
    "north": ToneSystem(
        code="north",
        label="北部通用四调",
        family="north",
        tones=("55", "35", "21", "53"),
        canonical_map={},
        variants={"55": ("55",), "35": ("35",), "21": ("21",), "53": ("53",)},
        source="TujiaNLP default",
    ),
    "ts": ToneSystem(
        code="ts",
        label="龙山他砂/坡脚（TS）",
        family="north",
        tones=("55", "24", "21", "51"),
        canonical_map={"24": "35", "51": "53"},
        variants={"55": ("55",), "24": ("24", "35"), "21": ("21",), "51": ("51", "53")},
        packs=("brassett-2006", "brassett-2006-book", "dict-2021-shangwu"),
        source="Zhou 2020 Table 5-1; Brassett et al. 2004",
    ),
    "fx": ToneSystem(
        code="fx",
        label="龙山凤溪（FX）",
        family="north",
        tones=("55", "35", "21", "53"),
        canonical_map={},
        variants={"55": ("55",), "35": ("35",), "21": ("21",), "53": ("53",)},
        packs=("dict-2002-guizhou", "hanyu-tujia-cidian"),
        source="Zhou 2020 Table 5-1; Zhang Weiquan 2006",
    ),
    "xr": ToneSystem(
        code="xr",
        label="保靖仙仁（XR）",
        family="north",
        tones=("55", "35", "33", "54", "31"),
        canonical_map={"54": "53", "31": "21"},
        variants={"33": ("33", "35"), "54": ("54", "53")},
        packs=("xianren-tujiayu",),
        source="Zhou 2020 Table 5-1; Dai & Tian 2005",
    ),
    "xl": ToneSystem(
        code="xl",
        label="泸溪潭溪（XL）",
        family="north",
        tones=("55", "35", "21", "53"),
        canonical_map={},
        variants={"55": ("55",), "35": ("35",), "21": ("21",), "53": ("53",)},
        packs=("luxi",),
        source="Zhou 2020 Table 5-1; Yang 2011",
    ),
    "cb": ToneSystem(
        code="cb",
        label="南部 Caji（CB）",
        family="south",
        tones=("55", "33", "35", "21", "13"),
        canonical_map={},
        variants={"55": ("55", "53"), "33": ("33", "31")},
        source="Zhou 2020 Section 5.1",
    ),
    "cj": ToneSystem(
        code="cj",
        label="南部 Caji（CJ）",
        family="south",
        tones=("53", "31", "35", "21", "13"),
        canonical_map={},
        variants={"53": ("53", "55"), "31": ("31", "33")},
        source="Zhou 2020 Section 5.1",
    ),
}

_ALIASES = {
    "northern": "north",
    "tji": "north",
    "southern": "cb",
    "tjs": "cb",
}

# The six Proto-Bizic tones. Reflexes are only listed where Zhou (2020: Table
# 5-3) gives a clear monosyllabic correspondence; *1M/*3 and *1L/*2 merge in
# TS/FX, so this table is for historical comparison, not for surface mapping.
# XL/XR/CB are not fully tabulated in the thesis and are left out on purpose.
PROTO_BIZIC_TONES = ("1H", "1M", "1L", "2", "3", "4")
PROTO_REFLEXES = {
    "1H": {"ts": "21", "fx": "21"},
    "1M": {"ts": "24", "fx": "35"},
    "1L": {"ts": "51", "fx": "53"},
    "2": {"ts": "51", "fx": "53"},
    "3": {"ts": "24", "fx": "35"},
    "4": {"ts": "21", "fx": "21"},
}


def get(code: str = "north") -> ToneSystem:
    key = (code or "north").strip().lower()
    key = _ALIASES.get(key, key)
    if key not in DIALECTS:
        raise ValueError(
            f"unknown tone system {code!r}; available: {', '.join(DIALECTS)}"
        )
    return DIALECTS[key]


def codes() -> tuple[str, ...]:
    return tuple(DIALECTS)


def available_tone_systems() -> list[str]:
    return list(DIALECTS)


def inventory(code: str = "north") -> tuple[str, ...]:
    return get(code).tones


def _ascii(tone: str) -> str:
    t = (tone or "").strip().translate(_SUP_TO_DIGIT)
    return _LETTER_TO_CHAO.get(t, t)


def normalize(tone: str, code: str = "north") -> str:
    """Validate a tone value against a dialect inventory, preserving it."""
    system = get(code)
    t = _ascii(tone)
    if t not in system.tones:
        raise ValueError(
            f"tone {tone!r} is not in {system.code} "
            f"({', '.join(system.tones)})"
        )
    return t


def to_canonical(tone: str, code: str = "north") -> str:
    """Map a dialect tone to the four-tone set when the mapping is clear.

    Unmapped tones are returned unchanged; callers should compare input and
    output if they need to know whether a mapping happened.
    """
    system = get(code)
    t = normalize(tone, code)
    return system.canonical_map.get(t, t)


def from_canonical(tone: str, code: str = "north") -> str:
    """Render a canonical tone in a dialect, using variants when needed."""
    system = get(code)
    t = normalize(tone, "north")
    if t in system.tones:
        return t
    reverse: dict[str, list[str]] = {}
    for src, dst in system.canonical_map.items():
        reverse.setdefault(dst, []).append(src)
    candidates = reverse.get(t, [])
    if len(candidates) == 1:
        return candidates[0]
    for phoneme, variants in system.variants.items():
        if t in variants:
            return phoneme
    return t


def from_pack(pack: str) -> str | None:
    """Best-effort mapping from a lexicon pack id to a tone system code."""
    for system in DIALECTS.values():
        if pack in system.packs:
            return system.code
    return None
