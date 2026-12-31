"""Runs the engine inside a web page, through Pyodide in a web worker.

The site uses this same Python code rather than a second version written in JavaScript.
Only the network differs: a page has to use the browser's own requests.
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import httpx
import numpy as np

from . import bench, report
from .agents import register_all
from .bus import Bus
from .creator import Creator, Mind
from .difficulty import FEATURES, DifficultyModel
from .domain import Article
from .grid import rows
from .learner import observations
from .llm import Groq
from .news import NewsError, WorldNews
from .planner import plan
from .table import play_all

Emit = Callable[[dict], None]
CACHE = Path("/tmp/crossloop")
READERS = {"surprise": 0.0, "keen": 1.0, "casual": -1.0}


class BrowserHttp:
    """The two calls we need from httpx.Client, made with the browser's XMLHttpRequest."""

    def get(self, url: str, headers: dict, params: dict) -> httpx.Response:
        return self._send("GET", str(httpx.URL(url, params=params)), headers, None)

    def post(self, url: str, headers: dict, json: dict) -> httpx.Response:
        return self._send("POST", url, headers | {"Content-Type": "application/json"}, json)

    def _send(self, method: str, url: str, headers: dict, body: dict | None) -> httpx.Response:
        from js import XMLHttpRequest  # only exists in the browser

        request = XMLHttpRequest.new()
        request.open(method, url, False)
        for name, value in headers.items():
            request.setRequestHeader(name, value)
        try:
            request.send(json.dumps(body) if body else None)
        except Exception as e:
            raise httpx.TransportError(f"The browser could not reach {httpx.URL(url).host}") from e
        wait = request.getResponseHeader("retry-after")
        return httpx.Response(
            request.status,
            headers={"retry-after": wait} if wait else {},
            content=str(request.responseText).encode(),
        )


class NewsFile:
    """News the visitor loaded themselves, in the format the command line caches."""

    def __init__(self, articles: list[dict]) -> None:
        self._articles = [Article(**a) for a in articles]

    def day(self, day: str) -> list[Article]:
        found = [a for a in self._articles if a.date == day]
        if not found:
            raise NewsError(f"Your news file has no stories dated {day}")
        return found


def simulate(options: dict, emit: Emit) -> None:
    """The learning loop on made-up readers. Needs no keys."""
    seed = int(options["seed"])
    py, rng = random.Random(seed), np.random.default_rng(seed)
    truth = bench.hidden_reader(rng)
    truth[0] += READERS[options["readers"]]
    blank = model = DifficultyModel.blank()
    for n in range(1, int(options["rounds"]) + 1):
        day = bench.news_day(py)
        layouts = int(options["layouts"])
        puzzle = plan(f"round-{n}", "", day, model.sample(rng), model.mean, py, layouts)
        plays = bench.simulate(puzzle, truth, rng)
        same = plan(f"round-{n}", "", day, blank.sample(rng), blank.mean, py, layouts)
        frozen = bench.simulate(same, truth, rng)
        model = model.update(*observations(puzzle, plays))
        emit(
            {
                "type": "round",
                "round": n,
                "grid": rows([w.placement for w in puzzle.words]),
                "solved": {p.persona: p.solved for p in plays},
                "frozen": {p.persona: p.solved for p in frozen},
                "predicted": puzzle.predicted,
                "beliefs": _beliefs(model),
            }
        )


def make(options: dict, emit: Emit) -> None:
    """The real thing: news, five agents, practice rounds, then one finished puzzle."""
    bus = Bus(listen=lambda m: emit(_describe(m)))
    http = BrowserHttp()

    def rest(seconds: float) -> None:
        if seconds > 3:
            emit({"type": "wait", "seconds": round(seconds)})
        time.sleep(seconds)

    def notice(text: str) -> None:
        emit({"type": "notice", "text": text})

    register_all(bus, Groq(options["groq_key"], CACHE / "llm", http, rest, notice))
    if options.get("articles"):
        news = NewsFile(options["articles"])
    else:
        news = WorldNews(options["news_key"], CACHE / "news", http, rest)
    mind = Mind.from_dict(options["mind"]) if options.get("mind") else Mind()
    creator = Creator(bus, mind, int(options["seed"]), int(options["layouts"]))
    last, practice = date.fromisoformat(options["day"]), int(options["rounds"])
    for n in range(practice, -1, -1):
        day = (last - timedelta(n)).isoformat()
        learn = n > 0
        name = f"round-{practice - n + 1}" if learn else f"web-{day}"
        emit({"type": "stage", "day": day, "practice": learn, "left": n})
        try:
            articles = news.day(day)
        except httpx.TransportError as e:
            raise NewsError(f"{e}. Try loading a news file instead") from e
        puzzle = creator.create(
            name,
            articles,
            explore=learn,
            progress=lambda n, layout: emit({"type": "search", "grid": rows(layout), "tried": n}),
        )
        cells = {w.id: [r * 9 + c for r, c in w.placement.cells()] for w in puzzle.words}
        emit({"type": "grid", "grid": rows([w.placement for w in puzzle.words]), "cells": cells})
        plays = play_all(bus, puzzle, articles)
        if learn:
            creator.learn(puzzle, plays)
        emit(
            {
                "type": "puzzle",
                "practice": learn,
                "puzzle": report.puzzle_json(puzzle, plays),
                "beliefs": _beliefs(creator.mind.model),
                "lessons": list(creator.mind.lessons),
            }
        )


def _beliefs(model: DifficultyModel) -> list[dict]:
    spread = np.sqrt(np.diag(model.cov))
    return [
        {"name": f, "mean": round(float(m), 3), "spread": round(float(s), 3)}
        for f, m, s in zip(FEATURES, model.mean, spread, strict=True)
    ]


def _words(count: int) -> str:
    return f"{count} word" if count == 1 else f"{count} words"


def _describe(message: dict) -> dict:
    """A bus message as one short line for the page."""
    meta, data = message["metadata"], message["parts"][0]["data"]
    asking = message["role"] == "ROLE_USER"
    skill, text = meta["skill"], ""
    if skill == "find_words":
        text = f"{len(data['stories'])} stories" if asking else _words(len(data["picks"]))
    elif skill == "write_clues":
        redo = asking and any("problems" in a for a in data["answers"])
        text = (
            f"{_words(len(data['answers']))} to {'fix' if redo else 'clue'}"
            if asking
            else f"Clues for {_words(len(data['clues']))}"
        )
    elif skill == "review_clues":
        count = len(data["clues"] if asking else data["problems"])
        text = (
            f"{count} pairs to check"
            if asking
            else (f"{count} sent back" if count else "All clear")
        )
    elif skill == "take_turn":
        text = f"{_words(len(data['open']))} left" if asking else data["thought"]
    elif skill == "review_plays":
        text = "How it was played" if asking else data["summary"]
    who = message["contextId"].partition("/")[2]
    event = {"type": "message", "agent": meta["agent"], "asking": asking, "text": text, "who": who}
    if skill == "take_turn" and asking:
        event["solved"] = [g["word"] for g in data["so_far"] if g["result"] == "right"]
    return event
