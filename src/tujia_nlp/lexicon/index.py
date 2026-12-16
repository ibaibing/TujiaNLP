"""Shared lexicon entry I/O and shape/tone index.

Used by speech-side consumers (e.g. tujia-asr) and anything that needs a
deduplicated word list plus syllable-shape statistics.

Southern entries (``variety`` / ``dialect`` 标注为南部) keep their own tone
values and are not forced into the northern four-tone set; syllables whose tone
falls outside the four-tone set still enter ``shapes()`` so they can take part
in shape-only matching, but never enter ``tones_for()``.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict

from ..syllable import TONE_VALUES, split_head


def read_entries(path):
    """Read lexicon rows from ``path`` (None, one file, or several files)."""
    if path is None or path == "":
        paths = []
    elif isinstance(path, (str, os.PathLike)):
        paths = [path]
    else:
        paths = list(path)
    entries = []
    for p in paths:
        if not str(p).strip():
            continue
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
    return entries


def is_southern_entry(entry) -> bool:
    """南部词条的调系不套北部四调，只按形状参与匹配。"""
    label = f"{entry.get('variety') or ''} {entry.get('dialect') or ''}".lower()
    return "南" in label or "south" in label


class LexiconIndex:
    """Deduplicated entry list with shape/tone statistics.

    The same headword ``w`` may come from several lexicons; the first occurrence
    wins so rows loaded earlier take precedence and duplicates do not inflate
    the word count.
    """

    def __init__(self, entries):
        seen, unique = set(), []
        for e in entries:
            head = e.get("w", "")
            if head:
                if head in seen:
                    continue
                seen.add(head)
            unique.append(e)
        self.entries = unique
        self.tone_counts = defaultdict(Counter)       # shape -> Counter(tone)
        self.word_pairs = defaultdict(int)            # (shape, tone) -> count
        self.word_counts = Counter()                  # word -> entry count
        # 非四调（如南部 33/13）的音节：保留形状供切分/词表校验，但不进调候选。
        self.extra_shapes = set()
        for e in self.entries:
            head = e.get("w", "")
            if head:
                self.word_counts[head] += 1
            southern = is_southern_entry(e)
            for shape, tone in split_head(head):
                if not shape or tone is None:
                    continue
                if tone not in TONE_VALUES:
                    # 只有明确标注为南部的词条才把非四调音节收进形状集合，
                    # 避免默认北部词表（含仙仁等北部变体调值）行为变化。
                    if southern:
                        self.extra_shapes.add(shape)
                    continue
                self.tone_counts[shape][tone] += 1
                self.word_pairs[(shape, tone)] += 1

    @classmethod
    def load(cls, path):
        """Read a lexicon; ``path`` may be None, one file, or several files."""
        return cls(read_entries(path))

    def extend(self, entries):
        """Append rows and refresh the syllable counts."""
        fresh = list(entries)
        if not fresh:
            return self
        self.__init__(self.entries + fresh)
        return self

    def add_variants(self, pairs):
        """Merge grammatical variant (shape, tone) pairs without counting them."""
        for shape, tone in pairs:
            if shape and tone is not None:
                if tone not in TONE_VALUES:
                    self.extra_shapes.add(shape)
                    continue
                self.tone_counts[shape][tone] += 0
                self.word_pairs[(shape, tone)] += 0

    def shapes(self):
        return set(self.tone_counts) | self.extra_shapes

    def tones_for(self, shape):
        """Tones seen for this shape in the lexicon, most frequent first."""
        return [t for t, _ in self.tone_counts.get(shape, Counter()).most_common()]

    def syllable_count(self):
        return len(self.shapes())

    def pair_count(self):
        return sum(len(v) for v in self.tone_counts.values())
