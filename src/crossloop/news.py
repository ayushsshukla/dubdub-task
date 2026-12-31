"""One day of Indian news from World News API (free plan: 50 points a day, last month).

Each day costs about 4 points and is kept in the local cache, never in the repo.
"""

from __future__ import annotations

import html
import json
import re
import time
from pathlib import Path

import httpx

from .domain import TOPICS, Article, Topic

URL = "https://api.worldnewsapi.com/search-news"
CATEGORIES: dict[Topic, str] = {
    "sports": "sports",
    "entertainment": "entertainment",
    "current_affairs": "politics,business,technology",
}
PER_TOPIC = 5
MAX_WORDS = 170  # keeps each player turn inside Groq's 8,000 tokens a minute


GRIM = re.compile(
    r"\b(murder|kill|dead|death|die[sd]?\b|dying|suicide|rape|molest|assault|stab|shot|shoot|gunned"
    r"|terror|blast|bomb|massacre|lynch|riot|crash|funeral|obituary|mourn|abuse|kidnap|victim)",
    re.I,
)


class NewsError(RuntimeError):
    pass


def shorten(text: str, limit: int = MAX_WORDS) -> str:
    """Whole sentences from the top of the story, up to `limit` words."""
    kept: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(text.split())):
        if kept and len(" ".join(kept).split()) + len(sentence.split()) > limit:
            break
        kept.append(sentence)
    return " ".join(" ".join(kept).split()[:limit])


def pick(raw: list[dict], topic: Topic, date: str, taken: set[str]) -> list[Article]:
    """The first distinct, properly dated, long enough stories. Tragedies come last."""
    chosen: list[Article] = []
    for item in sorted(raw, key=lambda i: bool(GRIM.search(i.get("title") or ""))):
        title = html.unescape(item.get("title") or "").strip()
        text = html.unescape(item.get("text") or "")
        url = item.get("url") or ""
        key = " ".join(sorted(set(re.findall(r"[a-z]{4,}", title.lower()))))
        if not key or key in taken or not url.startswith("http") or len(text.split()) < 80:
            continue
        if not (item.get("publish_date") or "").startswith(date):
            continue
        taken.add(key)
        id = f"{topic[0].upper()}{len(chosen) + 1}"
        chosen.append(Article(id, topic, title, shorten(text), url, date))
        if len(chosen) == PER_TOPIC:
            break
    return chosen


class WorldNews:
    def __init__(self, key: str, cache: Path, http: httpx.Client | None = None, sleep=time.sleep):
        self._key, self._cache, self._sleep = key, cache, sleep
        self._http = http or httpx.Client(timeout=60)

    def day(self, date: str) -> list[Article]:
        path = self._cache / f"{date}.json"
        if path.exists():
            return [Article(**a) for a in json.loads(path.read_text())]
        articles: list[Article] = []
        taken: set[str] = set()
        for topic in TOPICS:
            found = pick(self._search(topic, date), topic, date, taken)
            if len(found) < 3:
                raise NewsError(f"only {len(found)} usable {topic} stories on {date}")
            articles += found
            self._sleep(1.1)  # free plan: one request a second
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([a.__dict__ for a in articles], indent=1))
        return articles

    def _search(self, topic: Topic, date: str) -> list[dict]:
        r = self._http.get(
            URL,
            headers={"x-api-key": self._key},
            params={
                "source-country": "in",
                "language": "en",
                "categories": CATEGORIES[topic],
                "earliest-publish-date": f"{date} 00:00:00",
                "latest-publish-date": f"{date} 23:59:59",
                "sort": "publish-time",
                "sort-direction": "DESC",
                "number": 30,
            },
        )
        if r.is_error:
            raise NewsError(f"World News API: HTTP {r.status_code}: {r.text[:200]}")
        return r.json().get("news", [])
