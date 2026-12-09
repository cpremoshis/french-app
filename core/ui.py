"""Reusable UI pieces: page styling and headers, one flashcard deck (vocab and
sentences) and one chat component (text, voice and news conversations)."""
import html
import random

import pandas as pd
import streamlit as st

from . import ai, config, content

# Colors are derived from the current text color (currentColor), so the same CSS
# works in light and dark mode. The card's top stripe is a nod to the tricolore.
_CSS = """
<style>
.ea-eyebrow { font-size: .78rem; font-weight: 600; letter-spacing: .14em; text-transform: uppercase;
  opacity: .55; margin-bottom: -.6rem; }
.ea-card { position: relative; overflow: hidden; text-align: center; padding: 2.6rem 1.5rem 2.2rem;
  border-radius: 1.1rem; border: 1px solid color-mix(in srgb, currentColor 13%, transparent);
  background: color-mix(in srgb, currentColor 3.5%, transparent);
  box-shadow: 0 10px 30px -18px rgba(15, 30, 60, .45); }
.ea-card::before { content: ""; position: absolute; inset: 0 0 auto 0; height: 5px;
  background: linear-gradient(90deg, #2563eb 0 33.3%, color-mix(in srgb, currentColor 22%, transparent) 33.3% 66.6%,
  #e5484d 66.6% 100%); }
.ea-lang { font-size: .72rem; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; opacity: .5; }
.ea-target { font-family: Fraunces, serif; font-weight: 600; line-height: 1.2; margin: .35rem 0 0; }
.ea-english { font-size: 1.15rem; line-height: 1.4; opacity: .72; margin-top: .3rem; }
.ea-vocab .ea-target { font-size: 2.6rem; }
.ea-sentences .ea-target { font-size: 1.7rem; }
.ea-rule { width: 3rem; height: 1px; margin: 1.4rem auto; background: currentColor; opacity: .18; }
.ea-hidden { opacity: .3; letter-spacing: .3em; }
.ea-count { text-align: center; font-variant-numeric: tabular-nums; opacity: .65; font-size: .95rem; }
/* Previous/Next already show arrow icons; hide Streamlit's duplicate shortcut hint. */
button kbd[aria-label^="Shortcut"] { display: none; }
.ea-story h3 { font-family: Fraunces, serif; font-size: 1.35rem; line-height: 1.3; margin: 0 0 .5rem; }
.ea-story p { opacity: .85; line-height: 1.55; margin: 0; }
</style>
"""


def style() -> None:
    st.html(_CSS)


def header(title: str) -> None:
    st.html(f"<div class='ea-eyebrow'>{config.FLAG}&nbsp; {html.escape(config.APP_NAME)}</div>")
    st.title(title)


def restore(widget_key: str, default) -> None:
    """Streamlit drops a widget's state when you switch pages. Call this before creating the
    widget (without passing it a default) and keep() after, so a choice such as the topic or
    which card sides to show survives a trip to another page."""
    if widget_key not in st.session_state:
        st.session_state[widget_key] = st.session_state.get(f"_kept_{widget_key}", default)


def keep(widget_key: str, value) -> None:
    st.session_state[f"_kept_{widget_key}"] = value


def flashcards(df: pd.DataFrame, folder: str, kind: str) -> None:
    n = len(df)
    key = f"{kind}_{folder}"
    order_key, pos_key = f"{key}_order", f"{key}_pos"
    if len(st.session_state.get(order_key, [])) != n:  # new deck, or the file changed
        st.session_state[order_key] = random.sample(range(n), n)
        st.session_state[pos_key] = 0

    def step(delta: int) -> None:
        st.session_state[pos_key] = (st.session_state[pos_key] + delta) % n

    # Two pills that light up while their side of the card is shown; click to hide/show.
    target_label, english_label = f"{config.FLAG} {config.LANGUAGE}", "🇺🇸 English"
    restore("card_sides", [target_label, english_label])
    with st.container(horizontal=True, horizontal_alignment="center"):
        shown = st.pills("Show", [target_label, english_label], selection_mode="multi",
                         key="card_sides", label_visibility="collapsed")
    keep("card_sides", shown)

    pos = st.session_state[pos_key]
    row = df.iloc[st.session_state[order_key][pos]]
    target, english = row[config.LANGUAGE], row["English"]
    hidden = "<span class='ea-hidden'>• • •</span>"
    st.html(f"""
      <div class='ea-card ea-{kind}'>
        <div class='ea-lang'>{config.LANGUAGE}</div>
        <div class='ea-target'>{html.escape(target) if target_label in shown else hidden}</div>
        <div class='ea-rule'></div>
        <div class='ea-lang'>English</div>
        <div class='ea-english'>{html.escape(english) if english_label in shown else hidden}</div>
      </div>""")

    audio_file = content.audio_path(folder, target)
    if audio_file.exists():
        # Cards play on arrival; browsers may block it until the first click on the page.
        st.audio(str(audio_file), format="audio/mp3", autoplay=True)
    elif st.button("Listen", icon=":material/volume_up:", key=f"{key}_listen", width="stretch"):
        # Fallback for a card added without running audio generation in admin.py
        with st.spinner("Generating audio…"):
            st.audio(ai.speak_cached(content.spoken_text(target)), format="audio/mp3", autoplay=True)

    prev_col, count_col, next_col = st.columns([2, 1, 2], vertical_alignment="center")
    prev_col.button("Previous", icon=":material/arrow_back:", key=f"{key}_prev", shortcut="Left",
                    on_click=step, args=(-1,), width="stretch")
    count_col.html(f"<div class='ea-count'>{pos + 1} / {n}</div>")
    next_col.button("Next", icon=":material/arrow_forward:", icon_position="right", key=f"{key}_next",
                    type="primary", shortcut="Right", on_click=step, args=(1,), width="stretch")
    st.progress((pos + 1) / n)


_AVATARS = {"user": ":material/person:", "assistant": ":material/school:"}


def chat(key: str, system: str, *, voice: bool = False, model: str = config.CHAT_MODEL,
         starter: str | None = None) -> None:
    """A conversation with the tutor. History is kept per `key` for the session."""
    hist_key = f"chat_{key}"
    history: list[dict] = st.session_state.setdefault(hist_key, [])

    for message in history:
        with st.chat_message(message["role"], avatar=_AVATARS[message["role"]]):
            st.markdown(message["content"])
    reply_audio = st.session_state.pop(f"{hist_key}_audio", None)  # play each reply once
    if reply_audio:
        st.audio(reply_audio, format="audio/mp3", autoplay=True)

    user_text = None
    if voice:
        # A new widget key per turn clears the recorder after each exchange, and the
        # file_id check means one recording is never transcribed twice.
        recording = st.audio_input("Record your message", key=f"{hist_key}_mic_{len(history)}")
        if recording and recording.file_id != st.session_state.get(f"{hist_key}_last_rec"):
            st.session_state[f"{hist_key}_last_rec"] = recording.file_id
            with st.spinner("Transcribing…"):
                user_text = ai.transcribe(recording.getvalue())
            if not user_text:
                st.warning("Couldn't make out any speech. Try recording again.")
    else:
        user_text = st.chat_input(f"Write in {config.LANGUAGE}…", key=f"{hist_key}_input")

    if not history and starter and st.button("Start the conversation", icon=":material/play_arrow:",
                                              type="primary", key=f"{hist_key}_start"):
        user_text = starter

    if user_text:
        history.append({"role": "user", "content": user_text})
        try:
            with st.spinner("Thinking…"):
                reply = ai.chat(system, history, model)
                if voice:
                    st.session_state[f"{hist_key}_audio"] = ai.speak(reply)
        except Exception as error:
            history.pop()
            st.error(f"The tutor couldn't respond: {error}")
            return
        history.append({"role": "assistant", "content": reply})
        st.rerun()

    if history and st.button("Start over", icon=":material/restart_alt:", type="tertiary",
                             key=f"{hist_key}_reset"):
        del st.session_state[hist_key]
        st.rerun()
