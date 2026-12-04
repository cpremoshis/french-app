import html

import streamlit as st

from core import config, content, news, prompts, ui

st.set_page_config(page_title=config.APP_NAME, page_icon=config.FLAG, layout="centered")
ui.style()


def pick_topic() -> dict | None:
    """Topic selector shared by the topic-based pages; the choice carries between them."""
    topics = content.topics()
    if topics.empty:
        st.info("No topics yet. Add one with admin.py.", icon=":material/library_add:")
        return None
    records = topics.to_dict("records")
    names = [r["name"] for r in records]
    ui.restore("topic", names[0])
    if st.session_state["topic"] not in names:  # the remembered topic was renamed or removed
        st.session_state["topic"] = names[0]
    name = st.selectbox("Topic", names, key="topic")
    ui.keep("topic", name)
    return records[names.index(name)]


def card_page(kind: str, title: str) -> None:
    ui.header(title)
    topic = pick_topic()
    if not topic:
        return
    df = content.cards(topic["folder"], kind)
    if df is None or df.empty:
        st.info(f"“{topic['name']}” has no {kind} yet. Add them with admin.py.", icon=":material/info:")
        return
    ui.flashcards(df, folder=topic["folder"], kind=kind)


def vocabulary() -> None:
    card_page("vocab", "Vocabulary")


def sentences() -> None:
    card_page("sentences", "Sentences")


def conversation() -> None:
    ui.header("Conversation")
    topic = pick_topic()
    if not topic:
        return
    themes = topic["chat_topics"] or topic["name"]
    ui.chat(f"text_{topic['folder']}", prompts.topic_conversation(themes),
            starter="Parlons d'un sujet de votre choix.")


def voice_conversation() -> None:
    ui.header("Voice")
    ui.chat("voice", prompts.VOICE_CONVERSATION, voice=True)


def discuss_news() -> None:
    ui.header("News")
    try:
        stories = news.stories()
    except Exception as error:
        st.error(f"Couldn't load the news: {error}", icon=":material/cloud_off:")
        return
    if not stories:
        st.info("No stories available right now.", icon=":material/info:")
        return

    i = st.selectbox("Story", range(len(stories)), format_func=lambda i: stories[i]["title"])
    story = stories[i]
    with st.container(border=True):
        st.html(f"<div class='ea-story'><h3>{html.escape(story['title'])}</h3>"
                f"<p>{html.escape(story['summary'])}</p></div>")
        if story["link"].startswith("https://"):
            st.markdown(f"[Read the full article ↗]({story['link']})")  # theme's link color
    ui.chat(f"news_{content.slugify(story['title'])}",
            prompts.news_discussion(f"{story['title']}\n\n{story['summary']}"),
            voice=True, model=config.FAST_MODEL)


def newscasts() -> None:
    ui.header("Newscasts")
    files = sorted((p for p in config.NEWSCASTS_DIR.glob("*") if p.suffix in {".aac", ".mp3", ".m4a"}),
                   reverse=True)
    if not files:
        st.info("No newscasts recorded yet.", icon=":material/radio:")
        return
    newscast = st.selectbox("Newscast", files, index=None, format_func=lambda p: p.stem,
                            placeholder="Choose a broadcast")
    if newscast:
        mime = "audio/aac" if newscast.suffix == ".aac" else "audio/mpeg"
        st.audio(str(newscast), format=mime)
        st.download_button("Download", data=newscast.read_bytes(), file_name=newscast.name, mime=mime,
                           icon=":material/download:")


st.navigation([
    st.Page(voice_conversation, title="Voice", icon=":material/mic:", url_path="voice", default=True),
    st.Page(vocabulary, title="Vocabulary", icon=":material/style:", url_path="vocabulary"),
    st.Page(sentences, title="Sentences", icon=":material/format_quote:", url_path="sentences"),
    st.Page(conversation, title="Conversation", icon=":material/forum:", url_path="conversation"),
    st.Page(discuss_news, title="News", icon=":material/newspaper:", url_path="news"),
    st.Page(newscasts, title="Newscasts", icon=":material/radio:", url_path="newscasts"),
], position="top").run()
