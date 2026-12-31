"""Shared types and the rules of the assignment."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

SIZE = 9
WORDS = 8
TARGET = (5, 6)
MAX_PER_ARTICLE = 2

Topic = Literal["sports", "entertainment", "current_affairs"]
Style = Literal["direct", "tricky"]
TOPICS: tuple[Topic, ...] = ("sports", "entertainment", "current_affairs")
STYLES: tuple[Style, ...] = ("direct", "tricky")


@dataclass(frozen=True)
class Persona:
    name: str
    topic: Topic
    patience: int  # gives up after this many misses in a row


PERSONAS = (
    Persona("sports_fan", "sports", 3),
    Persona("entertainment_fan", "entertainment", 4),
    Persona("current_affairs_fan", "current_affairs", 6),
)


@dataclass(frozen=True)
class Article:
    id: str
    topic: Topic
    title: str
    text: str
    url: str
    date: str


@dataclass(frozen=True)
class Candidate:
    """A word from the news that could go in the grid, with one clue per style."""

    answer: str
    article: Article
    in_headline: bool
    clues: dict[Style, str]


@dataclass(frozen=True)
class Placement:
    answer: str
    row: int  # 0-based
    col: int
    direction: Literal["across", "down"]

    @property
    def lane(self) -> int:
        """The row of an across word, or the column of a down word."""
        return self.row if self.direction == "across" else self.col

    def cells(self) -> list[tuple[int, int]]:
        dr, dc = (0, 1) if self.direction == "across" else (1, 0)
        return [(self.row + dr * i, self.col + dc * i) for i in range(len(self.answer))]


@dataclass(frozen=True)
class PuzzleWord:
    id: str
    placement: Placement
    candidate: Candidate
    style: Style
    crossing: float  # share of letters that another word also uses

    @property
    def clue(self) -> str:
        return self.candidate.clues[self.style]


@dataclass(frozen=True)
class Puzzle:
    id: str
    date: str
    words: tuple[PuzzleWord, ...]
    predicted: dict[str, float]  # expected words solved, per persona


@dataclass(frozen=True)
class Attempt:
    word: str
    guess: str
    correct: bool


@dataclass(frozen=True)
class Play:
    persona: str
    attempts: tuple[Attempt, ...]
    gave_up: bool

    @property
    def solved(self) -> int:
        return sum(a.correct for a in self.attempts)


def letters(text: str) -> str:
    return re.sub(r"[^A-Z]", "", text.upper())


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[A-Z]+", text.upper()))
