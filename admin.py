"""Local content-management tool:  streamlit run admin.py

Not part of the deployed app (Streamlit Cloud serves app.py and pages/ only).
Writes into content/; commit and push the changes to publish them.
"""
import pandas as pd
import streamlit as st

from core import ai, config, content

st.set_page_config(page_title="Admin", page_icon=config.FLAG, layout="wide")
st.title(f"{config.APP_NAME} – Admin")
add_tab, edit_tab = st.tabs(["Add topic", "Edit content"])


def read_vocab(upload) -> pd.DataFrame:
    """Two-column CSV (French, English); a header row is optional."""
    df = pd.read_csv(upload, header=None, dtype=str, keep_default_na=False).iloc[:, :2]
    df.columns = content.COLUMNS
    if [str(c).strip().lower() for c in df.iloc[0]] == [c.lower() for c in content.COLUMNS]:
        df = df.iloc[1:]
    return df[df[config.LANGUAGE].str.strip() != ""].reset_index(drop=True)


def generate_audio(folders: list[str]) -> None:
    """Bring each topic's audio/ folder in line with its cards, with a progress bar."""
    bar = st.progress(0.0, text="Checking audio…")
    generated = removed = 0
    failures = []
    for folder in folders:
        new, gone, failed = content.sync_audio(
            folder, lambda done, total: bar.progress(done / total, text=f"{folder}: audio {done}/{total}"))
        generated, removed = generated + new, removed + gone
        failures += [f"{folder}: {text}" for text in failed]
    bar.empty()
    st.success(f"Audio up to date: {generated} file(s) generated and verified, "
               f"{removed} unused file(s) removed.")
    if failures:
        st.warning("These clips still failed a check after 3 tries (wrong words, or much longer than "
                   "the text needs). Listen to them, and consider rewording the card:\n\n"
                   + "\n".join(f"- {f}" for f in failures))


with add_tab:
    with st.form("add_topic"):
        name = st.text_input("Topic name", placeholder="La vie quotidienne")
        chat_topics = st.text_area("Conversation themes (comma-separated)",
                                   help="Used by the Conversation tool. Leave blank to use the topic name.")
        upload = st.file_uploader(f"Vocab CSV: two columns, {config.LANGUAGE} then English", type="csv")
        generate = st.checkbox("Generate example sentences", value=True)
        instructions = st.text_input("Special instructions for sentence generation (optional)")
        submitted = st.form_submit_button("Create topic", type="primary")
        st.caption("A topic with the same name is replaced.")

    if submitted:
        if not name.strip() or upload is None:
            st.error("A topic name and a vocab file are required.")
        else:
            try:
                vocab = read_vocab(upload)
                sentences = None
                if generate:
                    with st.spinner(f"Generating sentences for {len(vocab)} words…"):
                        rows = ai.generate_sentences(vocab[config.LANGUAGE].tolist(), instructions)
                    sentences = pd.DataFrame([(r["target"], r["english"]) for r in rows],
                                             columns=content.COLUMNS)
                folder = content.save_topic(name.strip(), chat_topics.strip(), vocab, sentences)
                st.success(f"Saved “{name}” to content/{folder}/. Commit and push to publish it.")
                generate_audio([folder])
                st.dataframe(sentences if sentences is not None else vocab, width="stretch")
            except Exception as error:
                st.error(f"Failed: {error}")

with edit_tab:
    topics = content.topics()
    if topics.empty:
        st.info("No topics yet.")
    else:
        topic_col, kind_col = st.columns(2)
        topic = topic_col.selectbox("Topic", topics.to_dict("records"), format_func=lambda t: t["name"])
        kind = kind_col.radio("File", ["vocab", "sentences"], horizontal=True)
        df = content.cards(topic["folder"], kind)
        edited = st.data_editor(df if df is not None else pd.DataFrame(columns=content.COLUMNS),
                                num_rows="dynamic", width="stretch",
                                key=f"edit_{topic['folder']}_{kind}")
        save_col, audio_col = st.columns(2)
        if save_col.button("Save changes", type="primary"):
            try:
                content.save_cards(topic["folder"], kind, edited.fillna(""))
                st.success("Saved. Commit and push to publish.")
                generate_audio([topic["folder"]])
            except Exception as error:
                st.error(f"Failed: {error}")
        if audio_col.button("Generate missing audio for all topics"):
            try:
                generate_audio(topics["folder"].tolist())
            except Exception as error:
                st.error(f"Failed: {error}")
