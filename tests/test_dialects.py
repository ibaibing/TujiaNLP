from __future__ import annotations

import pytest

from tujia_nlp import dialects, tones
from tujia_nlp.ye import split_tone, to_ipa, to_ye


def test_inventories():
    assert tones.inventory("ts") == ("55", "24", "21", "51")
    assert tones.inventory("fx") == ("55", "35", "21", "53")
    assert tones.inventory("xr") == ("55", "35", "33", "54", "31")
    assert tones.inventory("xl") == ("55", "35", "21", "53")
    assert tones.inventory("cb") == ("55", "33", "35", "21", "13")


def test_normalize_preserves_dialect_tone():
    assert tones.normalize("24", "ts") == "24"
    assert tones.normalize("51", "ts") == "51"
    assert tones.normalize("33", "xr") == "33"
    assert tones.normalize("54", "xr") == "54"
    assert tones.normalize("³³", "xr") == "33"


def test_normalize_rejects_tone_outside_inventory():
    with pytest.raises(ValueError):
        tones.normalize("35", "ts")
    with pytest.raises(ValueError):
        tones.normalize("53", "cb")


def test_to_canonical_is_partial():
    assert tones.to_canonical("24", "ts") == "35"
    assert tones.to_canonical("51", "ts") == "53"
    assert tones.to_canonical("54", "xr") == "53"
    assert tones.to_canonical("31", "xr") == "21"
    assert tones.to_canonical("33", "xr") == "33"  # unmapped, preserved
    assert tones.to_canonical("13", "cb") == "13"  # unmapped, preserved


def test_from_canonical():
    assert dialects.from_canonical("35", "ts") == "24"
    assert dialects.from_canonical("53", "ts") == "51"
    assert dialects.from_canonical("53", "xr") == "54"
    assert dialects.from_canonical("21", "xr") == "31"
    assert dialects.from_canonical("53", "cb") == "55"  # free variant


def test_ye_round_trip_per_dialect():
    assert to_ipa("laf", dialect="north") == "la35"
    assert to_ipa("laf", dialect="ts") == "la24"
    assert to_ipa("lav", dialect="ts") == "la51"
    assert to_ipa("lav", dialect="xr") == "la54"
    assert to_ipa("lar", dialect="xr") == "la31"
    assert to_ye("la24", dialect="ts") == "laf"
    assert to_ye("la51", dialect="ts") == "lav"
    assert to_ye("la54", dialect="xr") == "lav"
    assert to_ye("la31", dialect="xr") == "lar"


def test_split_tone_per_dialect():
    assert split_tone("la24", dialect="ts") == ("la", "24")
    assert split_tone("la2", dialect="north") == ("la", "35")
    with pytest.raises(ValueError):
        split_tone("la2", dialect="ts")


def test_pack_mapping():
    assert dialects.from_pack("brassett-2006") == "ts"
    assert dialects.from_pack("dict-2002-guizhou") == "fx"
    assert dialects.from_pack("xianren-tujiayu") == "xr"
    assert dialects.from_pack("luxi") == "xl"
    assert dialects.from_pack("unknown-pack") is None
