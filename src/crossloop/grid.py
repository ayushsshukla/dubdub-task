"""Fits words into a 9x9 crossword. Plain search, no LLM."""

from __future__ import annotations

import random

from .domain import SIZE, WORDS, Placement

Cell = tuple[int, int]


class Board:
    """A partly filled grid that only accepts legal crossword placements."""

    def __init__(self) -> None:
        self.placements: list[Placement] = []
        self._letter: dict[Cell, str] = {}
        self._used: set[tuple[Cell, str]] = set()  # cells already in an across/down word

    def crossings(self, p: Placement) -> int | None:
        """How many existing letters `p` would cross, or None if it does not fit."""
        filled, used, across = self._letter, self._used, p.direction == "across"
        start, end = (p.col, p.col + len(p.answer)) if across else (p.row, p.row + len(p.answer))
        if start < 0 or end > SIZE:
            return None
        line = p.row if across else p.col

        def cell(along: int, side: int = 0) -> Cell:
            return (line + side, along) if across else (along, line + side)

        if cell(start - 1) in filled or cell(end) in filled:
            return None
        crossed = 0
        for along, letter in enumerate(p.answer, start):
            here = cell(along)
            if here in filled:
                if filled[here] != letter or (here, p.direction) in used:
                    return None
                crossed += 1
            elif cell(along, 1) in filled or cell(along, -1) in filled:
                return None  # would touch a parallel word and form a stray run
        return crossed

    def with_word(self, p: Placement) -> Board:
        """A copy of the board with one more word on it."""
        board = Board()
        board.placements = [*self.placements, p]
        board._letter = self._letter | dict(zip(p.cells(), p.answer, strict=True))
        board._used = self._used | {(cell, p.direction) for cell in p.cells()}
        return board

    def options(self, answer: str) -> list[tuple[int, Placement]]:
        """Every legal way to cross `answer` with what is already on the board."""
        found = set()
        for (r, c), letter in self._letter.items():
            for i, own in enumerate(answer):
                if own == letter:
                    found.add(Placement(answer, r, c - i, "across"))
                    found.add(Placement(answer, r - i, c, "down"))
        scored = ((self.crossings(p), p) for p in found)
        return sorted(
            ((n, p) for n, p in scored if n), key=lambda x: (x[1].row, x[1].col, x[1].direction)
        )


def random_layout(
    answers: list[str], rng: random.Random, branch: int = 3, budget: int = 14
) -> list[Placement] | None:
    """One random connected 8-word layout, by depth-first search with a small budget.

    Two habits keep room for all 8 words: start at the edge, and prefer even lanes, so
    parallel words have a gap between them. Together they give about 2.5x more legal
    grids per second than unguided search.
    """
    nodes = 0

    def extend(board: Board, pool: list[str]) -> Board | None:
        nonlocal nodes
        if len(board.placements) == WORDS:
            return board
        nodes += 1
        if nodes > budget or len(board.placements) + len(pool) < WORDS:
            return None
        moves = [(n, p) for answer in pool for n, p in board.options(answer)]
        moves.sort(key=lambda m: rng.random() + (m[0] - 1) + (m[1].lane % 2 == 0), reverse=True)
        for _, move in moves[:branch]:
            done = extend(board.with_word(move), [a for a in pool if a != move.answer])
            if done:
                return done
        return None

    first, *pool = rng.sample(answers, len(answers))
    start = Placement(first, rng.choice((0, SIZE - 1)), rng.randint(0, SIZE - len(first)), "across")
    board = extend(Board().with_word(start), pool)
    return board.placements if board else None


def crossing_share(p: Placement, layout: list[Placement]) -> float:
    others = {cell for q in layout if q is not p for cell in q.cells()}
    return sum(cell in others for cell in p.cells()) / len(p.answer)


def number(layout: list[Placement]) -> dict[str, Placement]:
    """Standard crossword ids (1A, 1D, 2A...), in reading order."""
    starts = sorted({(p.row, p.col) for p in layout})
    ids = {f"{starts.index((p.row, p.col)) + 1}{p.direction[0].upper()}": p for p in layout}
    return dict(sorted(ids.items(), key=lambda kv: (int(kv[0][:-1]), kv[0][-1])))


def rows(layout: list[Placement]) -> list[str]:
    grid = [["#"] * SIZE for _ in range(SIZE)]
    for p in layout:
        for (r, c), letter in zip(p.cells(), p.answer, strict=True):
            grid[r][c] = letter
    return ["".join(row) for row in grid]
