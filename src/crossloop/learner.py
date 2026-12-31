"""Turns plays into evidence for the difficulty model."""

from __future__ import annotations

import numpy as np

from .difficulty import word_features
from .domain import PERSONAS, Play, Puzzle


def observations(puzzle: Puzzle, plays: list[Play]) -> tuple[np.ndarray, np.ndarray]:
    """Feature rows and outcomes for every word attempted.

    Words left untouched after giving up are skipped: we never saw whether they were hard.
    """
    words = {w.id: w for w in puzzle.words}
    people = {u.name: u for u in PERSONAS}
    x = [word_features(people[p.persona], words[a.word]) for p in plays for a in p.attempts]
    y = [float(a.correct) for p in plays for a in p.attempts]
    return np.array(x), np.array(y)
