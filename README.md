# En Avant

A Streamlit app for practicing French: flashcards, AI conversation (text and voice), and discussion of current news.

## Tools

| Tool | What it does |
|---|---|
| Voice conversation | Speak with an AI tutor; it replies in French text and audio |
| Vocab review | Flashcards for a topic's word list, with audio |
| Sentences | Flashcards of example sentences for a topic, with audio |
| Conversation | Text chat with the tutor about the selected topic's themes |
| Discuss the news | Pick a current France 24 story and discuss it by voice |

**Newscasts** plays recorded broadcasts from `Newscasts/`. Each tool is a page in the top navigation bar.

## Setup

```bash
pip install -r requirements.txt
mkdir -p .streamlit && printf '[openai]\napi_key = "sk-..."\n' > .streamlit/secrets.toml
streamlit run app.py
```

On Streamlit Community Cloud, add the same `[openai]` secret in the app's settings.

## Adding content

Run the admin tool locally:

```bash
streamlit run admin.py
```

- **Add topic:** upload a two-column CSV (French, English). It can generate an example sentence per word, and it generates audio for every card.
- **Edit content:** edit any topic's vocab or sentences in a table. Saving regenerates audio for changed cards only and removes audio that no card uses. "Generate missing audio for all topics" fills in any gaps.
Content is saved to `content/`. Commit and push it to publish.

```
content/
  topics.csv               folder,name,chat_topics
  <folder>/vocab.csv       French,English
  <folder>/sentences.csv   French,English
  <folder>/audio/*.mp3     pre-generated speech, one file per card
```

Each audio file is named by a hash of its French text, so the CSVs don't need an audio column. A card without an audio file falls back to generating speech on demand.

## Code layout

```
app.py          the pages and top navigation
admin.py        local content-management tool (not deployed)
.streamlit/     theme (config.toml); secrets.toml holds the API key and is not committed
core/config.py  language, model and path settings: the one place to retarget the app
core/prompts.py tutor system prompts
core/ai.py      OpenAI calls (chat, speech-to-text, text-to-speech, sentence generation)
core/content.py reading and writing study content
core/news.py    France 24 RSS feed
core/ui.py      page styling and the shared flashcard and chat components
```
