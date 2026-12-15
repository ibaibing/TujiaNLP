"""Segment-preserving parsing is independent of recognizer normalization."""

import unicodedata

import pytest

from tujia_nlp import syllable, tones


@pytest.mark.parametrize(
    "tone,letters", [("55", "˥˥"), ("35", "˧˥"), ("21", "˨˩"), ("53", "˥˧")]
)
def test_three_notations_at_nonfinal_boundaries(tone, letters):
    for mark in (tone, tones.to_superscript(tone), letters):
        assert syllable.parse_ipa_word(f"ŋa{mark}pi²¹") == [("ŋa", tone), ("pi", "21")]


@pytest.mark.parametrize(
    "shape",
    ["kã", "ẽ", "ĩ", "ũ", "õ", "tʰa", "ʦɿ", "ɣɨ", "xɯ", "ɤ", "ə", "ɲɛ", "ɨ\u0303"],
)
def test_shape_retained_in_nfc(shape):
    for form in ("NFC", "NFD"):
        raw = unicodedata.normalize(form, shape)
        assert syllable.parse_ipa_word(raw + "35") == [(shape, "35")]


def test_mixed_word_and_optional_missing_tone():
    parse = syllable.parse_ipa_word
    assert parse("ka\u0303³⁵sɿ˨˩a55") == [("kã", "35"), ("sɿ", "21"), ("a", "55")]
    assert parse("a55pi", allow_unmarked=True) == [("a", "55"), ("pi", None)]
    assert parse("a", allow_unmarked=True) == [("a", None)]
    with pytest.raises(ValueError, match="missing tone"):
        parse("a55pi")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "35",
        "35ka",
        "ka33",
        "ka²⁴pi21",
        "ka˥˩",
        "ka3⁵",
        "ka3˥",
        "a55²¹",
        "kã35 pi21",
        "a，pi",
        "ka35.",
        "a55-b21",
        "\u0303a55",
        "a0",
        "a˥",
    ],
)
def test_reject_malformed_or_unknown_mark_even_with_opt_in(text):
    with pytest.raises(ValueError):
        syllable.parse_ipa_word(text, allow_unmarked=True)


def test_existing_asr_path_still_expands_and_strips():
    assert syllable.split_head("ʦɿ⁵⁵kã³⁵") == [("tsɨ", 55), ("ka", 35)]
    assert syllable.clean_ipa("kãɿ") == "kaɿ"
    assert syllable.parse_ipa_word("ʦɿ⁵⁵kã³⁵") == [("ʦɿ", "55"), ("kã", "35")]


def test_dialect_tones_are_opt_in():
    # 默认仍是北部四调：24 报错；指定调系后按该方言的调值集合校验。
    with pytest.raises(ValueError):
        syllable.parse_ipa_word("ka²⁴")
    assert syllable.parse_ipa_word("ka²⁴", dialect="ts") == [("ka", "24")]
