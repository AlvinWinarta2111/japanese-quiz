# JLPT Quiz

A minimalist, black-themed randomized quiz for JLPT N5-N3 vocabulary, with
auto-graded answers and persistent progress tracking.

## Features

- Level selection via a `Start Test` button that opens a modal with word/kanji
  counts for that level before you begin (no sidebar).
- Three question types, chosen per session: meaning (kanji/kana → English),
  reading (kanji → hiragana/romaji), and kanji recall (English → kanji,
  multiple choice).
- Fully automated grading, no self-marking:
  - Reading answers accept either romaji (Hepburn or Kunrei spelling) or kana,
    canonicalized to hiragana before comparing.
  - Meaning answers are fuzzy-matched against a list of accepted synonyms per
    word, tolerant of typos and rephrasing.
  - Kanji recall is multiple choice, since typing kanji needs an IME most
    browsers don't have set up.
- Every attempt is logged to Supabase (level, question type, word, correct or
  not), with a Stats tab showing accuracy by level, by question type, and
  your most-missed words.

## Project structure

```
app.py                    # tabs, level dialog, quiz view, stats view
data/
  n5.json, n4.json, n3.json   # pre-built vocab data (see SOURCES.md)
  level_stats.json            # word/unique-kanji counts per level
  SOURCES.md                  # dataset attribution
scripts/
  build_dataset.py        # regenerates the data/*.json files from source
utils/
  quiz_logic.py            # random question selection + distractors
  answer_check.py          # reading/meaning auto-grading
  supabase_client.py        # attempt logging + stats queries
db/
  schema.sql                # Supabase table setup (own schema, see below)
.streamlit/
  config.toml                # dark theme
  secrets.toml.example       # copy to secrets.toml and fill in
```

## Setup

1. **Install dependencies** (Python 3.10+):
   ```
   pip install -r requirements.txt
   ```

2. **Data**: `data/*.json` is already built and committed, so this step is
   optional. To regenerate from the source lists (e.g. to pick up upstream
   corrections):
   ```
   python scripts/build_dataset.py
   ```

3. **Database**: open the Supabase SQL Editor for your project (the same one
   your EMS app uses, if you want everything in one place) and run
   `db/schema.sql`. Then go to **Project Settings → Data API → Exposed
   schemas** and add `jlpt_quiz` to the list. Supabase does not expose custom
   schemas automatically, only `public`, so this step is required or the app
   will get a "schema must be one of the following: public" error.

   The table lives in its own `jlpt_quiz` schema specifically so it cannot
   collide with any of EMS's tables, regardless of what EMS calls them.

4. **Secrets**: copy the example file and fill in your project's values:
   ```
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```
   Use the Supabase project URL and anon key (Project Settings → API).

5. **Run locally**:
   ```
   streamlit run app.py
   ```

## Deploying

Same pattern as EMS: push this to a GitHub repo, deploy on Streamlit
Community Cloud, and paste the contents of `secrets.toml` into the app's
**Secrets** panel in the Streamlit Cloud dashboard (don't commit the real
file, it's gitignored). If the app goes idle and you want it to stay warm,
add a GitHub Actions workflow that pings the app URL on a schedule, the same
way EMS does, that file wasn't generated here since it's a small addition
you can drop in whenever you're ready for it.
