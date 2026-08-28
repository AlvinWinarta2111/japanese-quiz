"""
Supabase persistence for quiz attempts.

IMPORTANT: this app's table lives in its own Postgres schema (jlpt_quiz),
not the default `public` schema, specifically so it can share the same
Supabase project as the EMS expense tracker without any risk of name
collisions, regardless of what EMS's table names happen to be. See
db/schema.sql for the DDL, and README.md for setup notes.
"""

import streamlit as st
from supabase import create_client, Client

SCHEMA = "jlpt_quiz"
TABLE = "attempts"


@st.cache_resource
def get_client() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)


def _table():
    return get_client().schema(SCHEMA).table(TABLE)


def log_attempt(level: str, question_type: str, word_id: str, was_correct: bool) -> None:
    try:
        _table().insert(
            {
                "level": level,
                "question_type": question_type,
                "word_id": word_id,
                "was_correct": was_correct,
            }
        ).execute()
    except Exception as e:  # noqa: BLE001
        st.toast(f"Couldn't save that attempt: {e}", icon="⚠️")


def fetch_attempts(limit: int = 5000) -> list[dict]:
    try:
        resp = (
            _table()
            .select("*")
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return resp.data or []
    except Exception as e:  # noqa: BLE001
        st.toast(f"Couldn't load stats: {e}", icon="⚠️")
        return []
