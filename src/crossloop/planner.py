"""Chooses the 8 words, their clue styles and the layout most likely to hit the target."""

from __future__ import annotations

import itertools
import random
from collections import Counter
from collections.abc import Callable

import numpy as np

from .difficulty import features, sigmoid, word_features
from .domain import (
    MAX_PER_ARTICLE,
    PERSONAS,
    STYLES,
    TARGET,
    WORDS,
    Candidate,
    Placement,
    Puzzle,
    PuzzleWord,
    tokens,
)
from .grid import crossing_share, number, random_layout

ENOUGH_TRIES = 1_500  # stop here if any grid was found
MAX_TRIES = 20_000
STYLE_MIXES = np.array(list(itertools.product((0, 1), repeat=WORDS)))  # 1 = tricky


class NoLayoutError(RuntimeError):
    pass


def solved_distribution(p: np.ndarray, patience: int) -> np.ndarray:
    """P(solves k words) for each row of per-word chances, including giving up.

    Assumes the player starts with the words it finds easiest.
    """
    p = -np.sort(-p, axis=1)
    batch, n = p.shape
    alive = np.zeros((batch, patience, n + 1))  # [misses in a row, solved]
    alive[:, 0, 0] = 1
    stopped = np.zeros((batch, n + 1))
    for i in range(n):
        hit = p[:, i, None]
        new = np.zeros_like(alive)
        new[:, 0, 1:] = alive.sum(axis=1)[:, :-1] * hit
        new[:, 1:, :] = alive[:, :-1, :] * (1 - hit)[:, :, None]
        stopped += alive[:, -1, :] * (1 - hit)
        alive = new
    return stopped + alive.sum(axis=1)


def _chances(weights: np.ndarray, words: list[tuple[Candidate, float]]) -> np.ndarray:
    """Solve chances with shape [persona, style mix, word]."""
    z = np.array(
        [
            [
                [
                    np.dot(
                        weights,
                        features(u, c.article.topic, c.in_headline, s, crossing, len(c.answer)),
                    )
                    for s in STYLES
                ]
                for c, crossing in words
            ]
            for u in PERSONAS
        ]
    )
    return sigmoid(z[:, np.arange(len(words)), STYLE_MIXES])


def _score(chances: np.ndarray) -> np.ndarray:
    """Chance of landing in the target band: average over personas plus the worst one."""
    hit = np.array(
        [
            solved_distribution(chances[i], u.patience)[:, TARGET[0] : TARGET[1] + 1].sum(axis=1)
            for i, u in enumerate(PERSONAS)
        ]
    )
    return hit.mean(axis=0) + hit.min(axis=0)


def expected_solved(weights: np.ndarray, words: tuple[PuzzleWord, ...]) -> dict[str, float]:
    result = {}
    for u in PERSONAS:
        x = np.array([word_features(u, w) for w in words])
        dist = solved_distribution(sigmoid(x @ weights)[None, :], u.patience)[0]
        result[u.name] = round(float(dist @ np.arange(len(dist))), 2)
    return result


def _varied(layout: list[Placement], by_answer: dict[str, Candidate]) -> bool:
    per_article = Counter(by_answer[p.answer].article.id for p in layout)
    return max(per_article.values()) <= MAX_PER_ARTICLE


def _spoiled(layout: list[Placement], by_answer: dict[str, Candidate]) -> np.ndarray:
    """Style mixes in which some clue names another answer in the same grid."""
    answers = {p.answer for p in layout}
    names = np.array(
        [
            [bool(tokens(by_answer[p.answer].clues[s]) & (answers - {p.answer})) for s in STYLES]
            for p in layout
        ]
    )
    return names[np.arange(len(layout)), STYLE_MIXES].any(axis=1)


def plan(
    puzzle_id: str,
    date: str,
    candidates: list[Candidate],
    act_on: np.ndarray,
    believe: np.ndarray,
    rng: random.Random,
    layouts: int = 200,
    progress: Callable[[int, list[Placement]], None] | None = None,
) -> Puzzle:
    """Score `layouts` random grids with every clue-style mix, using the weights `act_on`.

    `believe` is the creator's best guess. It is only used for the recorded prediction.
    `progress` gets the best grid so far and how many were scored, now and then. A short word
    list fits few grids, so the search settles for what it has after `ENOUGH_TRIES`.
    """
    by_answer = {c.answer: c for c in candidates}
    best: tuple[float, list[Placement], np.ndarray] | None = None
    found = 0
    for attempt in range(MAX_TRIES if len(by_answer) >= WORDS else 0):
        if best and attempt >= ENOUGH_TRIES:
            break
        layout = random_layout(sorted(by_answer), rng)
        if layout is None or not _varied(layout, by_answer):
            continue
        words = [(by_answer[p.answer], crossing_share(p, layout)) for p in layout]
        spoiled = _spoiled(layout, by_answer)
        if spoiled.all():
            continue
        better = False
        scores = np.where(spoiled, -1.0, _score(_chances(act_on, words)))
        i = int(scores.argmax())
        if best is None or scores[i] > best[0]:
            best = (float(scores[i]), layout, STYLE_MIXES[i])
            better = True
        found += 1
        if progress and (better or found % 10 == 0):
            progress(found, best[1])
        if found == layouts:
            break
    if best is None:
        raise NoLayoutError(f"{len(by_answer)} candidate words gave no legal 8-word grid")
    _, layout, mix = best
    style_of = {p.answer: STYLES[m] for p, m in zip(layout, mix, strict=True)}
    words = tuple(
        PuzzleWord(
            id, p, by_answer[p.answer], style_of[p.answer], round(crossing_share(p, layout), 3)
        )
        for id, p in number(layout).items()
    )
    return Puzzle(puzzle_id, date, words, expected_solved(believe, words))
