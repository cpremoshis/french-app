"""Current French-language news stories, from the France 24 RSS feed.

One request for the whole feed replaces the old approach of scraping every
article page one by one.
"""
import html
import re
import xml.etree.ElementTree as ET

import requests
import streamlit as st

from . import config


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


@st.cache_data(ttl=config.NEWS_CACHE_SECONDS, show_spinner="Getting the news…")
def stories(limit: int = 20) -> list[dict]:
    response = requests.get(config.NEWS_FEED_URL, timeout=10,
                            headers={"User-Agent": "Mozilla/5.0 (language-learning app)"})
    response.raise_for_status()
    result = []
    for item in ET.fromstring(response.content).iter("item"):
        title = _clean(item.findtext("title", ""))
        summary = _clean(item.findtext("description", ""))
        if title and summary:
            result.append({"title": title, "summary": summary, "link": item.findtext("link", "")})
    return result[:limit]
