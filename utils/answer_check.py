"""
Automated answer checking for the two free-text question types.

Reading (kanji -> reading): the person can type romaji in either Hepburn
or Kunrei-shiki spelling, or type hiragana/katakana directly. We canonicalize
whatever they typed down to hiragana and compare it exactly to the stored
reading, rather than trying to whitelist every romanization spelling.

Meaning (kanji/kana -> English): the dataset stores a list of accepted
English synonyms per word. We normalize the typed answer (lowercase, strip
filler words and punctuation) and fuzzy-match it against each accepted
synonym, accepting if any of them clears a similarity threshold. This
tolerates minor typos and reordered words without being so loose that it
accepts unrelated answers.

Kanji recall (English -> kanji/kana) is multiple choice and does not need
text matching at all; it's handled directly in quiz_logic.py.
"""

import re
import unicodedata

import jaconv
from rapidfuzz import fuzz

MEANING_MATCH_THRESHOLD = 85  # 0-100, rapidfuzz token_set_ratio
FILLER_PREFIXES = ("to ", "a ", "an ", "the ")


def _is_kana_or_kanji(text: str) -> bool:
    for ch in text:
        if ch.isspace():
            continue
        if not (
            "\u3040" <= ch <= "\u30ff"  # hiragana + katakana
            or "\u4e00" <= ch <= "\u9fff"  # kanji
        ):
            return False
    return bool(text.strip())


def normalize_reading_input(user_input: str) -> str:
    """Canonicalize typed romaji or kana down to hiragana for comparison."""
    text = user_input.strip()
    if not text:
        return ""
    if _is_kana_or_kanji(text):
        return jaconv.kata2hira(text)
    # treat as romaji (handles both Hepburn and Kunrei-shiki spellings)
    return jaconv.kata2hira(jaconv.alphabet2kana(text.lower()))


def check_reading_answer(user_input: str, correct_hiragana: str) -> bool:
    return normalize_reading_input(user_input) == correct_hiragana.strip()


def normalize_meaning_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower().strip()
    text = re.sub(r"[^\w\s]", "", text)  # strip punctuation
    for prefix in FILLER_PREFIXES:
        if text.startswith(prefix):
            text = text[len(prefix):]
    return text.strip()


def check_meaning_answer(
    user_input: str, accepted_meanings: list[str], threshold: int = MEANING_MATCH_THRESHOLD
) -> bool:
    normalized_input = normalize_meaning_text(user_input)
    if not normalized_input:
        return False
    for meaning in accepted_meanings:
        normalized_meaning = normalize_meaning_text(meaning)
        # token_set_ratio (not token_sort_ratio) so "to have experience" still
        # matches the stored "experience" / "to experience" without penalizing
        # the extra words, while still catching genuinely wrong answers.
        score = fuzz.token_set_ratio(normalized_input, normalized_meaning)
        if score >= threshold:
            return True
    return False
