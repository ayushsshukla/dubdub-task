import json

import httpx
import pytest

from crossloop.agents.coach import Advice
from crossloop.agents.player import Turn
from crossloop.llm import Groq, LLMError, wait_asked
from crossloop.news import WorldNews, pick, shorten

GOOD = '{"summary": "ok", "lessons": []}'


def groq(tmp_path, replies, sleeps=None):
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return replies[min(len(sent), len(replies)) - 1]

    http = httpx.Client(transport=httpx.MockTransport(handler))
    sleep = (sleeps if sleeps is not None else []).append
    return Groq("test-key", tmp_path, http, sleep=sleep), sent


def ok(content):
    return httpx.Response(
        200, json={"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 50}}
    )


def test_replies_are_cached(tmp_path):
    client, sent = groq(tmp_path, [ok(GOOD)])
    for _ in range(2):
        assert client.ask("m", "s", "u", Advice, 100).summary == "ok"
    assert len(sent) == 1
    assert sent[0]["response_format"]["json_schema"]["strict"] is True


def test_waits_as_told_on_429_then_succeeds(tmp_path):
    sleeps = []
    client, sent = groq(
        tmp_path, [httpx.Response(429, headers={"retry-after": "7"}), ok(GOOD)], sleeps
    )
    assert client.ask("m", "s", "u", Advice, 100).summary == "ok"
    assert sleeps == [7.5]


def test_stops_clearly_when_the_daily_limit_is_gone(tmp_path):
    client, _ = groq(tmp_path, [httpx.Response(429, headers={"retry-after": "3600"})])
    with pytest.raises(LLMError, match="daily limit"):
        client.ask("m", "s", "u", Advice, 100)


def test_retries_a_reply_that_breaks_the_schema(tmp_path):
    client, sent = groq(tmp_path, [ok('{"nope": 1}'), ok(GOOD)])
    assert client.ask("m", "s", "u", Advice, 100).summary == "ok"
    assert [s["seed"] for s in sent] == [7, 8]
    assert [s["max_completion_tokens"] for s in sent] == [100, 1100]


def test_strict_schemas_close_every_object():
    schema = Turn.model_json_schema()
    for obj in (schema, *schema["$defs"].values()):
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])


def test_never_waits_unless_groq_asks(tmp_path):
    sleeps = []
    client, sent = groq(tmp_path, [ok(GOOD)], sleeps)
    for n in range(20):
        client.ask("m", "s", f"question {n}", Advice, 4000)
    assert len(sent) == 20 and not sleeps


@pytest.mark.parametrize(
    "text, seconds",
    [
        ("Please try again in 7.66s. Need more?", 7.66),
        ("Please try again in 1m2.5s.", 62.5),
        ("Please try again in 450ms.", 0.45),
        ("Please try again in 2h3m0s.", 7380),
        ("Slow down", 10),
    ],
)
def test_reads_the_wait_from_the_message_when_the_header_is_hidden(text, seconds):
    reply = httpx.Response(429, json={"error": {"message": text}})
    assert wait_asked(reply) == pytest.approx(seconds)


def story(n, date="2026-12-30 08:00:00", words=120):
    return {
        "title": f"Headline number{'abcdefghij'[n]} arrives",
        "text": "Word " * words + ".",
        "url": f"https://news.example/{n}",
        "publish_date": date,
    }


def test_news_drops_wrong_dates_duplicates_and_stubs_then_caches(tmp_path):
    bad = [story(0, date="2026-12-29 23:00:00"), story(1, words=10)]
    replies = iter(
        [
            [*bad, story(2), story(2), story(3), story(4)],
            [story(4), story(5), story(6), story(7)],
            [story(7), story(8), story(9), story(1)],
        ]
    )
    calls = []

    def handler(request):
        calls.append(request.url.params["categories"])
        return httpx.Response(200, json={"news": next(replies)})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    api = WorldNews("k", tmp_path, http, sleep=lambda s: None)
    articles = api.day("2026-12-30")
    assert [a.id for a in articles] == ["S1", "S2", "S3", "E1", "E2", "E3", "C1", "C2", "C3"]
    assert calls == ["sports", "entertainment", "politics,business,technology"]
    assert api.day("2026-12-30") == articles and len(calls) == 3


def test_shorten_keeps_whole_sentences():
    text = "One two three. Four five. Six seven eight nine."
    assert shorten(text, 5) == "One two three. Four five."


def test_news_decodes_titles_and_leaves_tragedies_for_last():
    raw = [story(1), story(2), story(3), story(4), story(5), story(6)]
    raw[0]["title"] = "Mau murder shakes town"
    raw[1]["title"] = "Bassey&#8217;s early goal"
    titles = [a.title for a in pick(raw, "sports", "2026-12-30", set())]
    assert titles[0] == "Bassey’s early goal" and "Mau murder shakes town" not in titles
