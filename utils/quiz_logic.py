"""
Builds a random question from the level dataset for whichever question
type is active. Reading and meaning questions are free-text (auto-graded
by answer_check.py). Kanji recall is multiple choice, since typing kanji
without an IME isn't practical in a browser text box.
"""

import json
import random
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

QUESTION_TYPES = ["meaning", "reading", "kanji_recall"]


@lru_cache(maxsize=None)
def load_level(level: str) -> list[dict]:
    path = DATA_DIR / f"{level.lower()}.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def load_level_stats() -> dict:
    path = DATA_DIR / "level_stats.json"
    return json.loads(path.read_text(encoding="utf-8"))


def all_entries(levels: tuple[str, ...] = ("N5", "N4", "N3")) -> list[dict]:
    """All word entries across the given levels, for the reference browser."""
    entries = []
    for level in levels:
        entries.extend(load_level(level))
    return entries


def build_question(level: str, question_types: list[str]) -> dict:
    """Pick a random word and a random allowed question type, and shape the
    prompt/answer/choices accordingly."""
    words = load_level(level)
    entry = random.choice(words)
    qtype = random.choice(question_types)

    if qtype == "meaning":
        return {
            "question_type": "meaning",
            "word_id": entry["id"],
            "prompt": entry["kanji"],
            "prompt_sub": entry["hiragana"],
            "entry": entry,
        }

    if qtype == "reading":
        return {
            "question_type": "reading",
            "word_id": entry["id"],
            "prompt": entry["kanji"],
            "entry": entry,
        }

    if qtype == "kanji_recall":
        distractor_pool = [w for w in words if w["id"] != entry["id"]]
        distractors = random.sample(distractor_pool, min(3, len(distractor_pool)))
        choices = [entry] + distractors
        random.shuffle(choices)
        return {
            "question_type": "kanji_recall",
            "word_id": entry["id"],
            "prompt": entry["gloss"],
            "choices": [
                {"id": c["id"], "kanji": c["kanji"], "hiragana": c["hiragana"]}
                for c in choices
            ],
            "entry": entry,
        }

    raise ValueError(f"Unknown question type: {qtype}")
