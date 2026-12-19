"""Tujia orthography utilities: tone notation, IPA <-> Ye, phone normalisation.

    from tujia_nlp import to_ye, to_ipa, format_syllable

    to_ye("la35")                  # "laf"
    to_ipa("laf")                  # "la35"
    format_syllable("la35", "ipa") # "la³⁵"

Submodules:

    tones       tone notation: Chao digits, superscripts, Ye tone letters
    ye          IPA syllable <-> Ye spelling (legacy and 2021 spellings accepted)
    corpus      corpus romanisation (x- = ɕ-, hh- = ɣ-) to IPA
    syllable    toned IPA word splitting and tone statistics
    inventory   closed syllable inventory: is_legal / nearest / analyze
    phone_norm  phone-symbol normalisation across recognisers
    zh_sound    pinyin / hanzi to approximate phone sequences
    lexicon     open vocabulary packs + shared index / query / bizic layers
"""

from . import corpus, dialects, inventory, lexicon, normalize
from .dialects import (
    ToneSystem,
    available_tone_systems,
    from_pack,
    inventory as tone_inventory,
    to_canonical,
)
from .lexicon import (
    Entry,
    LexiconIndex,
    LexiconLookup,
    fix_shiyong_syls,
    gloss_senses,
    is_southern_entry,
    normalize_row,
    pack_dir,
    pack_entries,
    pack_lexicon_path,
    pack_manifest,
    query_senses,
    read_entries,
    strip_tones,
)
from .normalize import (
    NormalizedInput,
    detect_input_type,
    normalize_ipa,
    prepare_input,
)
from .tones import (
    CHAO_TONES,
    CHAO_TO_LETTER,
    LETTER_TO_CHAO,
    from_letter,
    from_superscript,
    normalize,
    to_letter,
    to_superscript,
)
from .ye import (
    available_dialects,
    format_syllable,
    normalize_shape,
    split_tone,
    to_ipa,
    to_ye,
)

__version__ = "0.7.0"

__all__ = [
    "CHAO_TONES",
    "CHAO_TO_LETTER",
    "Entry",
    "LETTER_TO_CHAO",
    "LexiconIndex",
    "NormalizedInput",
    "LexiconLookup",
    "ToneSystem",
    "available_dialects",
    "available_tone_systems",
    "corpus",
    "detect_input_type",
    "dialects",
    "format_syllable",
    "from_letter",
    "from_pack",
    "from_superscript",
    "fix_shiyong_syls",
    "normalize_row",
    "gloss_senses",
    "inventory",
    "is_southern_entry",
    "lexicon",
    "normalize",
    "normalize_ipa",
    "normalize_shape",
    "pack_dir",
    "pack_entries",
    "pack_lexicon_path",
    "pack_manifest",
    "prepare_input",
    "query_senses",
    "read_entries",
    "split_tone",
    "strip_tones",
    "to_canonical",
    "to_ipa",
    "to_letter",
    "to_superscript",
    "to_ye",
    "tone_inventory",
    "__version__",
]
