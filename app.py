import random
from collections import Counter, defaultdict

import streamlit as st

from utils.answer_check import check_meaning_answer, check_reading_answer
from utils.quiz_logic import all_entries, build_question, load_level_stats
from utils.supabase_client import fetch_attempts, log_attempt

LEVELS = ["N5", "N4", "N3"]

LEVEL_DESCRIPTIONS = {
    "N5": "The entry point of the JLPT. Everyday words, basic verb forms, and the core particles used in classroom Japanese.",
    "N4": "Builds on N5 with a wider range of verb conjugations and vocabulary for daily situations.",
    "N3": "The bridge between basic and advanced Japanese, covering the vocabulary needed to follow ordinary conversations and simple written text.",
}

QUESTION_TYPE_LABELS = {
    "meaning": "Meaning (kanji/kana → English)",
    "reading": "Reading (kanji → hiragana/romaji)",
    "kanji_recall": "Kanji recall (English → kanji, multiple choice)",
}

st.set_page_config(
    page_title="JLPT Quiz",
    page_icon="🈴",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Theme / typography
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700&family=Inter:wght@400;500;600&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    .jp-prompt {
        font-family: 'Noto Sans JP', sans-serif;
        font-size: 4rem;
        font-weight: 500;
        text-align: center;
        margin: 1.5rem 0 0.25rem 0;
        line-height: 1.2;
    }
    .jp-prompt-sub {
        text-align: center;
        color: #9a9a9f;
        font-size: 1.1rem;
        margin-bottom: 1.5rem;
    }
    .level-card {
        border: 1px solid #2a2a2e;
        border-radius: 10px;
        padding: 1.25rem 1.25rem 1rem 1.25rem;
        background: #131316;
        height: 330px;
        display: flex;
        flex-direction: column;
        overflow: hidden;
    }
    .level-card h3 { margin: 0 0 0.35rem 0; }
    .level-card p { color: #a8a8ad; font-size: 0.92rem; line-height: 1.4; }
    .level-card .card-stats { margin-top: auto; padding-top: 0.5rem; }
    .hanko {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 2.1rem;
        height: 2.1rem;
        border-radius: 6px;
        background: #B5342C;
        color: #F2F0EA;
        font-family: 'Noto Sans JP', sans-serif;
        font-weight: 700;
        margin-right: 0.5rem;
    }
    .feedback-correct { color: #4CAF6D; font-weight: 600; font-size: 1.1rem; }
    .feedback-incorrect { color: #C0392B; font-weight: 600; font-size: 1.1rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
defaults = {
    "view": "home",
    "level": None,
    "qtypes": [],
    "current_q": None,
    "answered": False,
    "last_correct": None,
    "session_correct": 0,
    "session_total": 0,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


def start_session(level: str, qtypes: list[str]):
    st.session_state.view = "quiz"
    st.session_state.level = level
    st.session_state.qtypes = qtypes
    st.session_state.current_q = build_question(level, qtypes)
    st.session_state.answered = False
    st.session_state.last_correct = None
    st.session_state.session_correct = 0
    st.session_state.session_total = 0


def end_session():
    st.session_state.view = "home"
    st.session_state.current_q = None


def next_question():
    st.session_state.current_q = build_question(
        st.session_state.level, st.session_state.qtypes
    )
    st.session_state.answered = False
    st.session_state.last_correct = None


def submit_answer(is_correct: bool):
    st.session_state.answered = True
    st.session_state.last_correct = is_correct
    st.session_state.session_total += 1
    if is_correct:
        st.session_state.session_correct += 1
    q = st.session_state.current_q
    log_attempt(
        level=st.session_state.level,
        question_type=q["question_type"],
        word_id=q["word_id"],
        was_correct=is_correct,
    )


# ---------------------------------------------------------------------------
# Level selection dialog
# ---------------------------------------------------------------------------
@st.dialog("Start a test")
def start_test_dialog(level: str):
    stats = load_level_stats()[level]
    st.markdown(f"### {level}")
    st.caption(LEVEL_DESCRIPTIONS[level])
    c1, c2 = st.columns(2)
    c1.metric("Words", stats["words"])
    c2.metric("Unique kanji", stats["unique_kanji"])

    qtypes = st.multiselect(
        "Question types",
        options=list(QUESTION_TYPE_LABELS.keys()),
        default=list(QUESTION_TYPE_LABELS.keys()),
        format_func=lambda k: QUESTION_TYPE_LABELS[k],
    )

    if st.button("Begin", type="primary", disabled=not qtypes, use_container_width=True):
        start_session(level, qtypes)
        st.rerun()


# ---------------------------------------------------------------------------
# Reference dialog (a browsable glossary of every word, open from Home or
# from inside an active quiz session without losing quiz state)
# ---------------------------------------------------------------------------
@st.dialog("Kana & Kanji Reference", width="large")
def render_reference_dialog():
    st.caption("Every word in the dataset, with hiragana, katakana, and romaji.")
    c1, c2 = st.columns([1, 2])
    with c1:
        level_filter = st.selectbox("Level", ["All"] + LEVELS, key="ref_level")
    with c2:
        search = st.text_input(
            "Search",
            placeholder="Search kanji, kana, romaji, or English...",
            key="ref_search",
        )

    levels = tuple(LEVELS) if level_filter == "All" else (level_filter,)
    rows = [
        {
            "Level": e["level"],
            "Word": e["kanji"],
            "Hiragana": e["hiragana"],
            "Katakana": e["katakana"],
            "Romaji": e["romaji"],
            "Meaning": e["gloss"],
        }
        for e in all_entries(levels)
    ]

    if search:
        s = search.strip().lower()
        rows = [
            r
            for r in rows
            if s in r["Word"].lower()
            or s in r["Hiragana"].lower()
            or s in r["Katakana"].lower()
            or s in r["Romaji"].lower()
            or s in r["Meaning"].lower()
        ]

    st.caption(f"{len(rows)} entries")
    st.dataframe(rows, use_container_width=True, hide_index=True, height=420)


# ---------------------------------------------------------------------------
# Home view
# ---------------------------------------------------------------------------
def render_home():
    title_col, ref_col = st.columns([4, 1])
    with title_col:
        st.markdown("## <span class='hanko'>日</span>JLPT Quiz", unsafe_allow_html=True)
    with ref_col:
        st.write("")
        if st.button("📖 Reference", use_container_width=True):
            render_reference_dialog()

    tab_home, tab_stats = st.tabs(["Home", "Stats"])

    with tab_home:
        st.caption("Pick a level to start a randomized, auto-graded practice test.")
        stats = load_level_stats()
        cols = st.columns(3)
        for col, level in zip(cols, LEVELS):
            with col:
                s = stats[level]
                st.markdown(
                    f"""
                    <div class="level-card">
                        <h3>{level}</h3>
                        <p>{LEVEL_DESCRIPTIONS[level]}</p>
                        <p class="card-stats"><b>{s['words']}</b> words · <b>{s['unique_kanji']}</b> unique kanji</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.write("")
                if st.button("Start Test", key=f"start_{level}", use_container_width=True):
                    start_test_dialog(level)

    with tab_stats:
        render_stats()


def render_stats():
    attempts = fetch_attempts()
    if not attempts:
        st.info("No attempts logged yet. Finish a few questions and check back here.")
        return

    total = len(attempts)
    correct = sum(1 for a in attempts if a["was_correct"])
    st.metric("Overall accuracy", f"{correct / total:.0%}", f"{correct}/{total} attempts")

    st.markdown("#### By level")
    by_level = defaultdict(lambda: [0, 0])
    for a in attempts:
        by_level[a["level"]][1] += 1
        if a["was_correct"]:
            by_level[a["level"]][0] += 1
    cols = st.columns(len(LEVELS))
    for col, level in zip(cols, LEVELS):
        c, t = by_level.get(level, [0, 0])
        col.metric(level, f"{c / t:.0%}" if t else "—", f"{t} attempts")

    st.markdown("#### By question type")
    by_type = defaultdict(lambda: [0, 0])
    for a in attempts:
        by_type[a["question_type"]][1] += 1
        if a["was_correct"]:
            by_type[a["question_type"]][0] += 1
    for qtype, label in QUESTION_TYPE_LABELS.items():
        c, t = by_type.get(qtype, [0, 0])
        if t:
            st.progress(c / t, text=f"{label}: {c}/{t} ({c / t:.0%})")

    st.markdown("#### Words you miss most")
    miss_counter = Counter()
    seen_counter = Counter()
    for a in attempts:
        seen_counter[a["word_id"]] += 1
        if not a["was_correct"]:
            miss_counter[a["word_id"]] += 1
    worst = miss_counter.most_common(10)
    if worst:
        for word_id, misses in worst:
            st.write(f"`{word_id}` — missed {misses}/{seen_counter[word_id]} times")
    else:
        st.caption("No misses yet, nice work.")


# ---------------------------------------------------------------------------
# Quiz view
# ---------------------------------------------------------------------------
def render_quiz():
    level = st.session_state.level
    q = st.session_state.current_q
    entry = q["entry"]

    top_l, top_m, top_r = st.columns([3, 1, 1])
    with top_l:
        st.caption(
            f"{level} · session {st.session_state.session_correct}/{st.session_state.session_total}"
        )
    with top_m:
        if st.button("📖 Reference", key="ref_from_quiz", use_container_width=True):
            render_reference_dialog()
    with top_r:
        if st.button("End Test", use_container_width=True):
            end_session()
            st.rerun()

    if q["question_type"] == "meaning":
        render_meaning_question(q, entry)
    elif q["question_type"] == "reading":
        render_reading_question(q, entry)
    elif q["question_type"] == "kanji_recall":
        render_kanji_recall_question(q, entry)


def render_meaning_question(q, entry):
    st.markdown(f"<div class='jp-prompt'>{q['prompt']}</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='jp-prompt-sub'>{q['prompt_sub']}</div>", unsafe_allow_html=True)
    st.caption("What does this word mean, in English?")

    if not st.session_state.answered:
        with st.form(key=f"meaning_form_{entry['id']}"):
            answer = st.text_input("Your answer", label_visibility="collapsed", placeholder="Type the English meaning...")
            submitted = st.form_submit_button("Check", type="primary", use_container_width=True)
        if submitted:
            is_correct = check_meaning_answer(answer, entry["meanings"])
            submit_answer(is_correct)
            st.rerun()
    else:
        render_feedback(entry)


def render_reading_question(q, entry):
    st.markdown(f"<div class='jp-prompt'>{q['prompt']}</div>", unsafe_allow_html=True)
    st.caption("Type the reading, in hiragana or romaji.")

    if not st.session_state.answered:
        with st.form(key=f"reading_form_{entry['id']}"):
            answer = st.text_input("Your answer", label_visibility="collapsed", placeholder="e.g. keiken or けいけん")
            submitted = st.form_submit_button("Check", type="primary", use_container_width=True)
        if submitted:
            is_correct = check_reading_answer(answer, entry["hiragana"])
            submit_answer(is_correct)
            st.rerun()
    else:
        render_feedback(entry)


def render_kanji_recall_question(q, entry):
    st.markdown(f"<div class='jp-prompt' style='font-size:2.2rem;'>{q['prompt']}</div>", unsafe_allow_html=True)
    st.caption("Which word matches this meaning?")

    if not st.session_state.answered:
        cols = st.columns(2)
        for i, choice in enumerate(q["choices"]):
            with cols[i % 2]:
                if st.button(
                    f"{choice['kanji']} ({choice['hiragana']})",
                    key=f"choice_{choice['id']}_{entry['id']}_{i}",
                    use_container_width=True,
                ):
                    is_correct = choice["id"] == entry["id"]
                    submit_answer(is_correct)
                    st.rerun()
    else:
        render_feedback(entry)


def render_feedback(entry):
    if st.session_state.last_correct:
        st.markdown("<div class='feedback-correct'>Correct!</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='feedback-incorrect'>Not quite.</div>", unsafe_allow_html=True)

    st.markdown(
        f"""
        **{entry['kanji']}**
        &nbsp;·&nbsp; {entry['hiragana']}
        &nbsp;·&nbsp; {entry['katakana']}
        &nbsp;·&nbsp; *{entry['romaji']}*

        {entry['gloss']}
        """
    )
    if st.button("Next", type="primary", use_container_width=True):
        next_question()
        st.rerun()


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
if st.session_state.view == "quiz" and st.session_state.current_q is not None:
    render_quiz()
else:
    render_home()