import pytest

from tujia_nlp import normalize_ipa, prepare_input
from tujia_nlp.normalize import detect_input_type


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("kha⁵⁵ tsha⁵⁵", "kʰa⁵⁵ tsʰa⁵⁵"),
        ("phu⁵⁵ tha⁵⁵", "pʰu⁵⁵ tʰa⁵⁵"),
        ("tɕhi⁵⁵", "tɕʰi⁵⁵"),
        ("ʨhi⁵⁵ ʦha⁵⁵", "tɕʰi⁵⁵ tsʰa⁵⁵"),
        ("kʰ a⁵⁵", "kʰa⁵⁵"),
        ("ka ⁵⁵", "ka⁵⁵"),
        ("lia21ɕi21ke35tʰa⁵⁵", "lia²¹ɕi²¹ke³⁵tʰa⁵⁵"),
        ("mɤe33 la55", "mɤe³³ la⁵⁵"),
        ("ȵi³⁵ ʦa⁵⁵", "ɲi³⁵ tsa⁵⁵"),
        ("kʰa31", "kʰa³¹"),
    ],
)
def test_normalize_ipa_orthography(raw, expected):
    assert normalize_ipa(raw) == expected


def test_normalize_ipa_ignores_non_chao_superscript_noise():
    assert normalize_ipa("a⁶⁰") == "a⁶⁰"
    assert normalize_ipa("la⁵⁵ a⁶⁰") == "la⁵⁵ a⁶⁰"


def test_normalize_ipa_preserves_southern_tones_by_default():
    # 碗米坡/南部调值不能被折成北部四调
    out = normalize_ipa("mɤe33 la55", point="碗米坡")
    assert out == "mɤe³³ la⁵⁵"


def test_normalize_ipa_dialect_validation():
    # xr（保靖仙仁）有 31 调
    assert normalize_ipa("mɤe31", dialect="xr", validate_tone=True) == "mɤe³¹"
    # cb（南部 Caji）没有 31 调
    with pytest.raises(ValueError):
        normalize_ipa("mɤe31", dialect="cb", validate_tone=True)


def test_normalize_ipa_tone_style_and_removal():
    assert normalize_ipa("la³⁵", tone_style="ascii") == "la35"
    assert normalize_ipa("la35", keep_tone=False) == "la"
    assert normalize_ipa("la³⁵", keep_tone=False) == "la"


def test_prepare_input_does_not_touch_plain_english():
    res = prepare_input("the result")
    assert res.input_type == "unknown"
    assert res.normalized == "the result"


def test_detect_input_type():
    assert detect_input_type("") == "empty"
    assert detect_input_type("kha⁵⁵ tsha⁵⁵") == "ipa"
    assert detect_input_type("kha55 tsha55") == "ipa"
    assert detect_input_type("laf gangf") == "ye"
    assert detect_input_type("hhef") == "ye"
    assert detect_input_type("毕兹卡") == "zh"
    assert detect_input_type("把这句话翻译成土家语：kha⁵⁵") == "mixed"
    assert detect_input_type("hello") == "unknown"


def test_prepare_input_passes_dialect_and_point_through():
    res = prepare_input("kha⁵⁵", dialect="xl", point="泸溪潭溪")
    assert res.input_type == "ipa"
    assert res.normalized == "kʰa⁵⁵"
    assert res.dialect == "xl"
    assert res.point == "泸溪潭溪"
    assert "aspiration" in res.changes


def test_prepare_input_ye_and_hx():
    res = prepare_input("laf gangf")
    assert res.input_type == "ye"
    assert res.normalized == "la³⁵ kã³⁵"
    assert "ye_to_ipa" in res.changes

    res = prepare_input("hhef")
    assert res.input_type == "ye"
    assert res.normalized == "ɣɤ³⁵"


def test_prepare_input_mixed_keeps_chinese_and_normalises_ipa():
    res = prepare_input("把这句话翻译成土家语：kha⁵⁵ tsha⁵⁵")
    assert res.input_type == "mixed"
    assert res.normalized == "把这句话翻译成土家语：kʰa⁵⁵ tsʰa⁵⁵"


def test_prepare_input_zh_without_map_is_not_rewritten():
    res = prepare_input("毕兹卡")
    assert res.input_type == "zh"
    assert res.normalized == "毕兹卡"
    assert res.notes == ("no_homophone_map",)


def test_prepare_input_homophone_candidates_are_ambiguous():
    mapping = {
        "毕兹卡": ["pi³⁵ tsɿ²¹ kʰa⁵³", "pi³⁵ tsɿ²¹ kʰa⁵⁵"],
    }
    res = prepare_input("毕兹卡", homophone_map=mapping, point="来凤")
    assert res.input_type == "hanzi_homophone"
    assert res.normalized == "pi³⁵ tsɿ²¹ kʰa⁵³"
    assert res.candidates == ("pi³⁵ tsɿ²¹ kʰa⁵³", "pi³⁵ tsɿ²¹ kʰa⁵⁵")
    assert res.point == "来凤"


def test_prepare_input_as_dict_shape():
    res = prepare_input("kha⁵⁵")
    d = res.to_dict()
    assert d["normalized"] == "kʰa⁵⁵"
    assert d["input_type"] == "ipa"
    assert d["changes"] == ["aspiration"]
