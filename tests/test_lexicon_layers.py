"""Shared lexicon layers: index, query view and bizic projection."""
import gzip
import json

from tujia_nlp.lexicon import LexiconIndex, LexiconLookup
from tujia_nlp.lexicon import bizic, query


def _gz(obj) -> bytes:
    return gzip.compress(json.dumps(obj, ensure_ascii=False).encode("utf-8"))


# ── index ──────────────────────────────────────────────────────────────────

def test_index_dedupes_and_indexes_shapes():
    rows = [
        {"w": "ŋa⁵⁵", "g": "我", "pos": "pron", "variety": "北部"},
        {"w": "ŋa⁵⁵", "g": "我（重复）", "pos": "pron", "variety": "北部"},
        {"w": "mi³³", "g": "沉", "pos": "v", "variety": "北部土家语（仙仁）"},
    ]
    idx = LexiconIndex(rows)
    assert len(idx.entries) == 2                  # 同名首见优先
    assert idx.entries[0]["g"] == "我"
    assert idx.shapes() == {"ŋa"}                 # 北部非四调不进形状集合
    assert "mi" not in idx.shapes()
    assert idx.tones_for("ŋa") == [55]


def test_index_keeps_southern_non_four_tone_shapes():
    rows = [
        {"w": "a²¹ dze³³", "g": "手指", "pos": "n.", "variety": "南部"},
    ]
    idx = LexiconIndex(rows)
    assert idx.shapes() == {"a", "dze"}
    assert idx.tones_for("dze") == []             # 非四调不进调候选
    assert idx.syllable_count() == 2


# ── query ──────────────────────────────────────────────────────────────────

def test_query_helpers():
    assert query.strip_tones("a⁵⁵tsi³³") == "atsi"
    assert query.query_senses("擦黑（黄昏）") == ["擦黑", "黄昏"]
    assert query.gloss_senses("擦黑（黄昏）；傍晚") == ["擦黑", "傍晚"]


def test_lookup_and_verify(tmp_path):
    rows = [
        {"w_orth": "zɤ³⁵", "w_ipa": "zɤ35", "g": "酒", "pos": "名", "variety": ["龙山"],
         "n_sources": 3, "status": "canonical", "syl": ["zɤ"]},
        {"w_orth": "tsi³⁵ be²¹", "g": "喜欢", "pos": "动", "variety": ["保靖"],
         "n_sources": 1, "status": "", "syl": ["tsi", "be"]},
    ]
    path = tmp_path / "lex.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    lex = LexiconLookup(str(path))
    hits, match = lex.lookup_zh("酒")
    assert match == "exact" and hits[0].ipa == "zɤ³⁵"
    hits, match = lex.lookup_zh("酒", variety="保靖")
    assert match == "exact" and hits[0].ipa == "zɤ³⁵"   # variety 过滤为空时回退全部
    assert lex.lookup_zh("巧克力")[1] == "none"
    hits, match = lex.lookup_tj("zɤ55")                  # 去调查词
    assert match == "exact" and hits[0].senses == ["酒"]
    rep = lex.verify("zɤ³⁵ tsi³⁵ be²¹")
    assert rep["verified"] is True and rep["unknown"] == []


# ── bizic adapter ──────────────────────────────────────────────────────────

def test_bizic_projection():
    data = {
        "words": [
            {
                "id": "w1", "dialect": "北部", "dialects": ["北部"],
                "zh": "颗", "pos": "n.",
                "notations": {"ipa": [{"text": "-pu²⁴li⁵⁵", "method": "derived"}]},
                "attestations": [{"source": "a"}, {"source": "b"}],
            },
            {
                "id": "w2", "dialect": "北部", "dialects": ["北部"],
                "zh": "我", "pos": "pron.",
                "notations": {"ipa": [{"text": "ŋa⁵⁵", "method": "source"}]},
                "attestations": [{"source": "a"}],
            },
            {
                "id": "w3", "dialect": "北部", "dialects": ["北部"],
                "zh": "沉", "pos": "v.",
                "notations": {"ipa": [{"text": "mi³³", "method": "source"}]},
                "attestations": [{"source": "a"}],
            },
            {
                "id": "s1", "dialect": "南部", "dialects": ["南部"],
                "zh": "脓", "pos": "",
                "notations": {"ipa": [{"text": "dzi¹³ tsʰe³⁵", "method": "source"}]},
                "attestations": [{"source": "c"}],
            },
            {
                "id": "m1", "dialect": "北部", "dialects": ["北部", "南部"],
                "zh": "混合", "pos": "n.",
                "notations": {"ipa": [{"text": "a⁵⁵", "method": "source"}]},
                "attestations": [{"source": "c"}],
            },
            {
                "id": "n1", "dialect": "北部", "dialects": ["北部"],
                "zh": "的", "pos": "part.",
                "notations": {"ipa": [{"text": "-ti", "method": "source"}]},
                "attestations": [{"source": "a"}],
            },
        ]
    }
    rows, stats = bizic.parse_dictionary(_gz(data))
    by_pg = {r["pg"]: r for r in rows}
    assert "w1" in by_pg and by_pg["w1"]["w"] == "pu³⁵ li⁵⁵"
    assert by_pg["w1"]["variety"] == "北部"
    assert "w3" in by_pg and by_pg["w3"]["w"] == "mi³⁵"      # xr 33 -> 35
    assert "s1" in by_pg and by_pg["s1"]["w"] == "dzi¹³ tsʰe³⁵"  # 南部原调
    assert by_pg["s1"]["variety"] == "南部"
    assert "m1" not in by_pg and "n1" not in by_pg
    assert stats["north"] == 4 and stats["south"] == 1 and stats["not_in_scope"] == 1
    assert stats["skipped"] == {"no_tone": 1}
    assert stats["tone_systems"] == {"ts": 1, "north": 1, "xr": 1, "south": 1}
    assert stats["tone_map"] == {"24→35": 1, "33→35": 1}
