"""The web page's entry points, without a browser."""

import json
import random
import time

import pytest
from fakes import FakeLLM, FakeNews

from crossloop import web
from crossloop.creator import single_word
from crossloop.news import NewsError


def test_simulation_reports_every_round_as_plain_json():
    events = []
    web.simulate({"rounds": 2, "seed": 1, "layouts": 2, "readers": "keen"}, events.append)
    assert [e["round"] for e in json.loads(json.dumps(events))] == [1, 2]


def test_make_practises_then_finishes_a_puzzle(monkeypatch):
    monkeypatch.setattr(web, "Groq", lambda *args: FakeLLM())
    days = ["2026-12-29", "2026-12-30"]
    articles = [a.__dict__ for d in days for a in FakeNews().day(d)]
    options = {
        "groq_key": "x",
        "articles": articles,
        "day": days[1],
        "rounds": 1,
        "seed": 0,
        "layouts": 5,
    }
    events = []
    web.make(options, events.append)
    puzzles = [e for e in json.loads(json.dumps(events)) if e["type"] == "puzzle"]
    assert [(p["practice"], p["puzzle"]["news_date"]) for p in puzzles] == [
        (True, days[0]),
        (False, days[1]),
    ]
    assert {e["agent"] for e in events if e["type"] == "message"} == {
        "scout",
        "writer",
        "editor",
        "player",
        "coach",
    }


def test_a_short_word_list_still_finishes_quickly():
    from crossloop.bench import LEXICON, news_day
    from crossloop.difficulty import DifficultyModel
    from crossloop.planner import plan

    day = [c for c in news_day(random.Random(4), len(LEXICON))][:12]
    blank, seen = DifficultyModel.blank().mean, []
    start = time.monotonic()
    puzzle = plan("p", "", day, blank, blank, random.Random(1), 200, lambda n, _: seen.append(n))
    assert len(puzzle.words) == 8 and seen
    assert time.monotonic() - start < 30


@pytest.mark.parametrize(
    "text, word", [("Kohli", "KOHLI"), ("Kohli’s", "KOHLI"), ("New Delhi", ""), ("—", "")]
)
def test_single_word(text, word):
    assert single_word(text) == word


def test_news_file_without_the_day_says_so():
    with pytest.raises(NewsError, match="no stories dated"):
        web.NewsFile([]).day("2026-12-30")
