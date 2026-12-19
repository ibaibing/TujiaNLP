from tujia_nlp.lexicon.orthography import fix_shiyong_syls, normalize_row


def test_fix_shiyong_pinyin_style_syls():
    assert fix_shiyong_syls(["po", "ga", "de"], ["shiyong-tujiayu"]) == ["pʰo", "ka", "te"]
    assert fix_shiyong_syls(["a", "da", "de"], ["shiyong-tujiayu"]) == ["a", "ta", "te"]


def test_fix_shiyong_keeps_ipa_rows():
    # 已经包含 IPA 字符的行不应再改
    assert fix_shiyong_syls(["pʰo", "ka", "te"], ["shiyong-tujiayu"]) == ["pʰo", "ka", "te"]


def test_fix_shiyong_skips_other_packs():
    assert fix_shiyong_syls(["po", "ga", "de"], ["dict-2021-shangwu"]) == ["po", "ga", "de"]


def test_normalize_row_updates_orth_and_flags():
    row = {
        "packs": ["shiyong-tujiayu"],
        "syl": ["po", "ga", "de"],
        "tone": ["35", "53", "21"],
        "w_orth": "po³⁵ga⁵³de²¹",
        "w_ipa": "po35 ga53 de21",
        "flags": [],
    }
    out = normalize_row(row)
    assert out["syl"] == ["pʰo", "ka", "te"]
    assert out["w_orth"] == "pʰo³⁵ka⁵³te²¹"
    assert out["w_ipa"] == "pʰo35 ka53 te21"
    assert "orthography-fixed" in out["flags"]
    # 原始 dict 不被原地改写
    assert row["syl"] == ["po", "ga", "de"]
