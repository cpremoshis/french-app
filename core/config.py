"""Every language-, model- and path-specific setting lives here.

To retarget the app at another language, change the values in this file and
the prompts in prompts.py; nothing else should need to change.
"""
from pathlib import Path

APP_NAME = "En Avant"
FLAG = "🇫🇷"
LANGUAGE = "French"  # used in prompts and as the CSV column header
LANG_CODE = "fr"     # ISO 639-1 code, passed to speech-to-text

# Models
CHAT_MODEL = "gpt-6-luna"   # conversation tools
FAST_MODEL = "gpt-5-mini"   # news discussion and sentence generation
STT_MODEL = "gpt-transcribe"
# tts-1/tts-1-hd guess the language from the text and often read short French
# phrases with English pronunciation; this model takes explicit instructions.
TTS_MODEL = "gpt-4o-mini-tts-2025-12-15"  # pinned snapshot, so the voice can't change underneath us
TTS_VOICE = "cedar"
TTS_INSTRUCTIONS = (
    "Speak in French with a clear, natural, native Parisian French accent. "
    "Read the text exactly as written, at a moderate pace for a language learner."
)

# How many past messages are sent with each chat request (caps token use).
CHAT_CONTEXT_MESSAGES = 20

# Paths (resolved from the repo root, so they work locally and on Streamlit Cloud)
ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content"
TOPICS_FILE = CONTENT_DIR / "topics.csv"
NEWSCASTS_DIR = ROOT / "Newscasts"

NEWS_FEED_URL = "https://www.france24.com/fr/rss"
NEWS_CACHE_SECONDS = 60 * 60
