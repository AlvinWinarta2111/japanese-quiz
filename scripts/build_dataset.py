"""
Downloads the JLPT N5/N4/N3 vocabulary lists and normalizes them into a single
schema the app can consume: kanji/expression, hiragana, katakana, romaji,
a list of accepted English meanings, and a display-only full gloss.

Source data: elzup/jlpt-word-list (MIT licensed), itself built from
tanos.co.uk JLPT vocabulary lists (Jonathan Waller, CC-BY) via
jamsinclair/open-anki-jlpt-decks. See data/SOURCES.md for attribution.

Run this once to (re)generate data/n5.json, data/n4.json, data/n3.json.
Requires: pip install pykakasi
"""

import csv
import io
import json
import re
import urllib.request
from pathlib import Path

import pykakasi

RAW_BASE = "https://raw.githubusercontent.com/elzup/jlpt-word-list/master/src"
LEVELS = ["n5", "n4", "n3"]

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

PAREN_RE = re.compile(r"\([^)]*\)")

kks = pykakasi.kakasi()


def fetch_csv(level: str) -> list[dict]:
    url = f"{RAW_BASE}/{level}.csv"
    with urllib.request.urlopen(url) as resp:
        text = resp.read().decode("utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def to_hiragana(kana: str) -> str:
    # jaconv-free path: pykakasi handles kana->kana conversion fine too
    result = kks.convert(kana)
    return "".join(item["hira"] for item in result)


def to_katakana(hira: str) -> str:
    return "".join(
        chr(ord(ch) + 0x60) if "\u3041" <= ch <= "\u3096" else ch for ch in hira
    )


def to_romaji(hira: str) -> str:
    result = kks.convert(hira)
    return "".join(item["hepburn"] for item in result)


def split_meanings(raw_meaning: str) -> list[str]:
    """Strip parenthetical usage notes, then split on top-level commas/semicolons."""
    stripped = PAREN_RE.sub("", raw_meaning)
    parts = re.split(r"[;,]", stripped)
    cleaned = [p.strip() for p in parts if p.strip()]
    # de-dupe while preserving order
    seen = set()
    out = []
    for c in cleaned:
        if c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)
    return out or [raw_meaning.strip()]


def build_level(level: str) -> list[dict]:
    rows = fetch_csv(level)
    entries = []
    for i, row in enumerate(rows):
        expression = row["expression"].strip()
        reading = row["reading"].strip()
        meaning = row["meaning"].strip()

        hira = to_hiragana(reading)
        kata = to_katakana(hira)
        romaji = to_romaji(hira)
        is_loanword = expression == kata

        entries.append(
            {
                "id": f"{level}-{i:04d}",
                "level": level.upper(),
                "kanji": expression,
                "hiragana": hira,
                "katakana": kata,
                "romaji": romaji,
                "meanings": split_meanings(meaning),
                "gloss": meaning,
                "is_loanword": is_loanword,
            }
        )
    return entries


def main():
    DATA_DIR.mkdir(exist_ok=True)
    summary = {}
    for level in LEVELS:
        entries = build_level(level)
        out_path = DATA_DIR / f"{level}.json"
        out_path.write_text(
            json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        unique_kanji = set()
        for e in entries:
            for ch in e["kanji"]:
                if "\u4e00" <= ch <= "\u9fff":
                    unique_kanji.add(ch)
        summary[level.upper()] = {
            "words": len(entries),
            "unique_kanji": len(unique_kanji),
        }
        print(f"{level.upper()}: {len(entries)} words -> {out_path}")

    (DATA_DIR / "level_stats.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Wrote data/level_stats.json:", summary)


if __name__ == "__main__":
    main()
