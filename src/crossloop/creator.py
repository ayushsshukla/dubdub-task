"""The creator: news in, puzzle out, and an update after every play."""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .bus import Bus
from .difficulty import DifficultyModel
from .domain import (
    STYLES,
    TOPICS,
    Article,
    Candidate,
    Play,
    Puzzle,
    Style,
    letters,
    tokens,
)
from .learner import observations
from .planner import plan

NAME = "creator"
REVISIONS = 1


@dataclass(frozen=True)
class Mind:
    """Everything the creator has learned. Saving this saves the creator."""

    model: DifficultyModel = field(default_factory=DifficultyModel.blank)
    lessons: tuple[str, ...] = ()
    seen: tuple[str, ...] = ()  # dates it has learned from

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "difficulty": self.model.to_dict(),
            "lessons": list(self.lessons),
            "seen": list(self.seen),
        }
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    @classmethod
    def load(cls, path: Path) -> Mind:
        return cls.from_dict(json.loads(path.read_text()))

    @classmethod
    def from_dict(cls, d: dict) -> Mind:
        return cls(
            DifficultyModel.from_dict(d["difficulty"]), tuple(d["lessons"]), tuple(d["seen"])
        )


def gives_away(answer: str, clue: str) -> bool:
    """True if the clue contains the answer, or a word sharing its first 5 letters."""
    stem = answer[:5]
    return answer in letters(clue) or (
        len(stem) >= 4 and any(t.startswith(stem) for t in tokens(clue))
    )


def single_word(text: str) -> str:
    """The word itself, without a possessive or stray marks. Empty for a phrase."""
    parts = [t for t in re.findall(r"[A-Z]+", text.upper()) if len(t) > 1]
    return parts[0] if len(parts) == 1 else ""


def facts(answer: str, article: Article) -> str:
    """The headline plus up to two sentences that mention the answer."""
    sentences = re.split(r"(?<=[.!?])\s+", article.text)
    hits = [s for s in sentences if answer in tokens(s)][:2]
    return " | ".join([article.title, *(hits or sentences[:1])])


class Creator:
    def __init__(self, bus: Bus, mind: Mind, seed: int = 0, layouts: int = 200) -> None:
        self._bus, self.mind, self._seed, self._layouts = bus, mind, seed, layouts

    def create(self, puzzle_id: str, news: list[Article], explore: bool, progress=None) -> Puzzle:
        """Make a puzzle. While training, `explore` acts on a sampled belief instead of the mean."""
        date = news[0].date
        believe = self.mind.model.mean
        act_on = believe
        if explore:
            seed = [self._seed, int(date.replace("-", ""))]
            act_on = self.mind.model.sample(np.random.default_rng(seed))
        headlines = set().union(*(tokens(a.title) for a in news))
        words = self._words(puzzle_id, news)
        candidates = [
            Candidate(w, words[w], w in headlines, clues)
            for w, clues in self._clued(puzzle_id, words).items()
        ]
        rng = random.Random(f"{self._seed}-{date}")
        return plan(puzzle_id, date, candidates, act_on, believe, rng, self._layouts, progress)

    def learn(self, puzzle: Puzzle, plays: list[Play]) -> str:
        """Update from the plays alone. Returns the coach's summary."""
        advice = self._bus.send(
            NAME,
            "review_plays",
            puzzle.id,
            {
                "words": [
                    {
                        "clue": w.clue,
                        "style": w.style,
                        "answer": w.candidate.answer,
                        "topic": w.candidate.article.topic,
                        "in_headline": w.candidate.in_headline,
                        "guesses": {
                            p.persona: a.guess or "(blank)"
                            for p in plays
                            for a in p.attempts
                            if a.word == w.id
                        },
                    }
                    for w in puzzle.words
                ],
                "solved": {p.persona: p.solved for p in plays},
                "lessons": list(self.mind.lessons),
            },
        )
        self.mind = Mind(
            self.mind.model.update(*observations(puzzle, plays)),
            tuple(advice["lessons"]),
            (*self.mind.seen, puzzle.date),
        )
        return advice["summary"]

    def _words(self, context: str, news: list[Article]) -> dict[str, Article]:
        """Scouted words that really are in their story."""
        found: dict[str, Article] = {}
        for topic in TOPICS:
            stories = {a.id: a for a in news if a.topic == topic}
            payload = {
                "stories": [
                    {"story": a.id, "title": a.title, "text": a.text} for a in stories.values()
                ]
            }
            for pick in self._bus.send(NAME, "find_words", context, payload)["picks"]:
                word = single_word(pick["word"])
                named = stories.get(pick["story"])
                # The scout sometimes mislabels the story, so look in the others too.
                order = [named, *stories.values()] if named else stories.values()
                story = next((a for a in order if word in tokens(f"{a.title} {a.text}")), None)
                if (
                    story
                    and re.fullmatch(r"[A-Z]{3,9}", word)
                    and not any(w.startswith(word[:5]) for w in found)
                ):
                    found[word] = story
        return found

    def _clued(self, context: str, words: dict[str, Article]) -> dict[str, dict[Style, str]]:
        """Writer and editor go back and forth; clues that never pass are dropped."""
        todo = {w: {"answer": w, "facts": facts(w, a)} for w, a in words.items()}
        done: dict[str, dict[Style, str]] = {}
        for _ in range(REVISIONS + 1):
            if not todo:
                break
            written = self._bus.send(
                NAME,
                "write_clues",
                context,
                {"answers": list(todo.values()), "lessons": list(self.mind.lessons)},
            )["clues"]
            pairs: dict[str, dict[Style, str]] = {
                c["answer"].upper(): {s: c[s].strip() for s in STYLES} for c in written
            }
            problems: dict[str, list[str]] = {
                w: [f"{s} clue gives the answer away" for s in STYLES if gives_away(w, pairs[w][s])]
                if w in pairs
                else ["no clue was written"]
                for w in todo
            }
            clean = [w for w in todo if not problems[w]]
            if clean:
                review = self._bus.send(
                    NAME, "review_clues", context, {"clues": [todo[w] | pairs[w] for w in clean]}
                )
                for p in review["problems"]:
                    if p["answer"].upper() in problems:
                        problems[p["answer"].upper()].append(f"{p['style']}: {p['problem']}")
            done |= {w: pairs[w] for w in todo if not problems[w]}
            todo = {w: todo[w] | {"problems": problems[w]} for w in todo if problems[w]}
        return done
