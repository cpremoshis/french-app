"""All OpenAI calls: chat, speech-to-text, text-to-speech and sentence generation."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher

import streamlit as st
from openai import OpenAI

from . import config, prompts


@st.cache_resource
def client() -> OpenAI:
    return OpenAI(api_key=st.secrets["openai"]["api_key"])


def chat(system: str, history: list[dict], model: str = config.CHAT_MODEL) -> str:
    """history is a list of {"role": "user"|"assistant", "content": str}."""
    recent = history[-config.CHAT_CONTEXT_MESSAGES:]
    response = client().chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, *recent],
    )
    return response.choices[0].message.content.strip()


def transcribe(audio: bytes) -> str:
    response = client().audio.transcriptions.create(
        model=config.STT_MODEL,
        file=("speech.wav", audio, "audio/wav"),
        language=config.LANG_CODE,
    )
    return response.text.strip()


def _speech(api: OpenAI, text: str) -> bytes:
    return api.audio.speech.create(model=config.TTS_MODEL, voice=config.TTS_VOICE, input=text,
                                   instructions=config.TTS_INSTRUCTIONS).content


def speak(text: str) -> bytes:
    return _speech(client(), text)


VOICE_SETTINGS = (config.TTS_MODEL, config.TTS_VOICE, config.TTS_INSTRUCTIONS)


@st.cache_data(show_spinner=False, persist="disk")
def speak_cached(text: str, settings: tuple = VOICE_SETTINGS) -> bytes:
    """Fallback for a card whose pre-generated audio file is missing.
    `settings` is only part of the cache key, so changing the voice invalidates old clips."""
    return speak(text)


def _normalize(text: str) -> str:
    return re.sub(r"[^\w']+", " ", text.lower()).strip()


def _sounds_right(api: OpenAI, audio: bytes, text: str) -> bool:
    """Transcribe without a language hint, so audio read in the wrong language fails the check."""
    heard = api.audio.transcriptions.create(
        model=config.STT_MODEL, file=("clip.mp3", audio, "audio/mpeg")).text
    return SequenceMatcher(None, _normalize(text), _normalize(heard)).ratio() >= 0.8


def _length_ok(audio: bytes, text: str) -> bool:
    """Catch clips padded with silence or dragged out. The API's MP3s are a constant 128 kbps
    (16,000 bytes/s); allow a slow learner pace of ~9 characters/s plus 2 s of lead-in/out."""
    return len(audio) / 16_000 <= len(text) / 9 + 2


def synthesize_files(jobs: dict, on_progress=None, attempts: int = 3) -> list[str]:
    """Write verified speech for each {Path: text} in parallel; on_progress(done, total) runs on
    the caller's thread. Returns the texts that still failed a check (their last attempt is kept)."""
    api = client()  # fetched once here; worker threads have no Streamlit context

    def work(item) -> str | None:
        path, text = item
        path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(attempts):
            audio = _speech(api, text)
            path.write_bytes(audio)
            # length check first: it's free, the transcription check is an API call
            if _length_ok(audio, text) and _sounds_right(api, audio, text):
                return None
        return text

    failures = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for done, failed in enumerate(pool.map(work, jobs.items()), 1):
            if failed:
                failures.append(failed)
            if on_progress:
                on_progress(done, len(jobs))
    return failures


# --- Sentence generation (used by admin.py) ---------------------------------

_SENTENCE_SCHEMA = {
    "name": "sentences",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "sentences": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string"},
                        "english": {"type": "string"},
                    },
                    "required": ["target", "english"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["sentences"],
        "additionalProperties": False,
    },
}


def _generate_chunk(api: OpenAI, words: list[str], instructions: str) -> list[dict]:
    response = api.chat.completions.create(
        model=config.FAST_MODEL,
        messages=[
            {"role": "system", "content": prompts.sentence_generation(instructions)},
            {"role": "user", "content": "\n".join(words)},
        ],
        response_format={"type": "json_schema", "json_schema": _SENTENCE_SCHEMA},
    )
    return json.loads(response.choices[0].message.content)["sentences"]


def generate_sentences(words: list[str], instructions: str = "", chunk_size: int = 20) -> list[dict]:
    """Return [{"target": ..., "english": ...}], one per word, generated in parallel chunks."""
    words = [re.sub(r"\([^)]*\)", "", w).strip() for w in words]  # drop "(notes)"
    chunks = [words[i:i + chunk_size] for i in range(0, len(words), chunk_size)]
    api = client()  # fetched once here; worker threads have no Streamlit context
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = pool.map(lambda chunk: _generate_chunk(api, chunk, instructions), chunks)
    return [row for chunk in results for row in chunk]
