"""Study content on disk.

content/
  topics.csv                 folder,name,chat_topics
  <folder>/vocab.csv         French,English
  <folder>/sentences.csv     French,English
  <folder>/audio/<hash>.mp3  pre-generated speech, named by a hash of the French text
"""
import hashlib
import re
import unicodedata
from pathlib import Path

import pandas as pd
import streamlit as st

from . import ai, config

COLUMNS = [config.LANGUAGE, "English"]
TOPIC_COLUMNS = ["folder", "name", "chat_topics"]


@st.cache_data(show_spinner=False)
def _read_csv(path: str, _mtime: float) -> pd.DataFrame:
    # _mtime is part of the cache key, so editing a file invalidates its cached copy
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _load(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    return _read_csv(str(path), path.stat().st_mtime)


def topics() -> pd.DataFrame:
    df = _load(config.TOPICS_FILE)
    return df if df is not None else pd.DataFrame(columns=TOPIC_COLUMNS)


def cards(folder: str, kind: str) -> pd.DataFrame | None:
    """kind is "vocab" or "sentences". Returns None if the topic has no such file."""
    df = _load(config.CONTENT_DIR / folder / f"{kind}.csv")
    if df is None:
        return None
    df = df[COLUMNS]
    return df[(df[COLUMNS[0]] != "") & (df["English"] != "")].reset_index(drop=True)


def slugify(name: str) -> str:
    """ASCII folder name, avoiding the accent/Unicode-normalization path bugs of the old app."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "topic"


def save_topic(name: str, chat_topics: str, vocab: pd.DataFrame,
               sentences: pd.DataFrame | None) -> str:
    folder = slugify(name)
    topic_dir = config.CONTENT_DIR / folder
    topic_dir.mkdir(parents=True, exist_ok=True)
    vocab[COLUMNS].to_csv(topic_dir / "vocab.csv", index=False)
    if sentences is not None:
        sentences[COLUMNS].to_csv(topic_dir / "sentences.csv", index=False)

    index = topics()
    index = index[index["folder"] != folder]
    row = pd.DataFrame([{"folder": folder, "name": name, "chat_topics": chat_topics}])
    pd.concat([index, row], ignore_index=True).to_csv(config.TOPICS_FILE, index=False)
    return folder


def save_cards(folder: str, kind: str, df: pd.DataFrame) -> None:
    df[COLUMNS].to_csv(config.CONTENT_DIR / folder / f"{kind}.csv", index=False)


def spoken_text(text: str) -> str:
    """What gets read aloud: the card text without "(notes)"."""
    return re.sub(r"\([^)]*\)", "", text).strip()


def audio_path(folder: str, text: str) -> Path:
    """Files are named by a hash of the text and the voice settings: edited cards get new audio,
    unchanged ones keep theirs, and changing the voice in config.py regenerates everything."""
    key = "\n".join([spoken_text(text), *ai.VOICE_SETTINGS])
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    return config.CONTENT_DIR / folder / "audio" / f"{digest}.mp3"


def sync_audio(folder: str, on_progress=None) -> tuple[int, int, list[str]]:
    """Generate audio for any card that lacks it and delete audio no card uses.
    Returns (generated, removed, texts whose audio failed verification)."""
    wanted: dict[Path, str] = {}
    for kind in ("vocab", "sentences"):
        df = cards(folder, kind)
        if df is not None:
            for text in df[config.LANGUAGE]:
                if spoken_text(text):
                    wanted[audio_path(folder, text)] = spoken_text(text)

    missing = {path: text for path, text in wanted.items() if not path.exists()}
    failures = ai.synthesize_files(missing, on_progress) if missing else []

    removed = 0
    for path in (config.CONTENT_DIR / folder / "audio").glob("*.mp3"):
        if path not in wanted:
            path.unlink()
            removed += 1
    return len(missing), removed, failures
