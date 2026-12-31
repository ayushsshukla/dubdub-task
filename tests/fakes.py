"""Stand-ins for Groq and the news API, so the whole loop can run offline.

The fake player is honest: it can only solve a word it can find in its own prompt.
"""

import json
import random

from crossloop.agents.coach import Advice
from crossloop.agents.editor import Problem, Review
from crossloop.agents.player import Guess, Turn
from crossloop.agents.scout import Pick, Picks
from crossloop.agents.writer import CluePair, Clues
from crossloop.bench import LEXICON
from crossloop.domain import TOPICS, Article, tokens


class FakeNews:
    def day(self, date: str) -> list[Article]:
        rng = random.Random(date)
        words = iter(rng.sample(LEXICON, 60))
        articles = []
        for topic in TOPICS:
            for n in range(1, 6):
                a, b, c, d = (next(words).title() for _ in range(4))
                articles.append(
                    Article(
                        f"{topic[0].upper()}{n}",
                        topic,
                        f"{a} and {b} make waves",
                        f"The {a} came first. Later the {c} met the {d}.",
                        f"https://example.com/{date}/{topic}/{n}",
                        date,
                    )
                )
        return articles


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []
        self._answer_to: dict[str, str] = {}
        self._rejected: set[str] = set()

    def ask(self, model, system, user, reply, max_tokens):
        self.calls.append((reply.__name__, system, user))
        return getattr(self, f"_{reply.__name__.lower()}")(system, json.loads(user))

    def _picks(self, system, data):
        skip = {"THE", "AND", "MAKE", "WAVES", "CAME", "FIRST", "LATER", "MET"}
        picks = [
            Pick(story=s["story"], word=w.title())
            for s in data["stories"]
            for w in sorted(tokens(s["title"] + " " + s["text"]) - skip)
        ]
        return Picks(picks=[*picks, Pick(story=data["stories"][0]["story"], word="INVENTED")])

    def _clues(self, system, data):
        pairs = []
        for item in data["answers"]:
            answer, revised = item["answer"], "problems" in item
            tag = len(self._answer_to)
            direct, tricky = f"Plain hint {tag}", f"Sly hint {tag}"
            if not revised and answer.startswith("A"):
                direct = f"Obviously {answer.lower()}s"  # leaks; must be sent back
            self._answer_to |= {direct: answer, tricky: answer}
            pairs.append(CluePair(answer=answer, direct=direct, tricky=tricky))
        return Clues(clues=pairs)

    def _review(self, system, data):
        fresh = [c["answer"] for c in data["clues"] if c["answer"] not in self._rejected]
        self._rejected |= set(fresh[:1])
        return Review(
            problems=[Problem(answer=a, style="tricky", problem="too vague") for a in fresh[:1]]
        )

    def _turn(self, system, data):
        known = tokens(system)
        guesses = []
        for w in data["open"]:
            answer = self._answer_to[w["clue"]]
            guesses.append(Guess(word=w["word"], answer=answer if answer in known else ""))
        guesses.sort(key=lambda g: g.answer == "")
        return Turn(thought="Start with what I read.", guesses=guesses)

    def _advice(self, system, data):
        n = len(data["lessons"]) + 1
        return Advice(summary="Too many blanks.", lessons=[*data["lessons"], f"Lesson {n}"])
