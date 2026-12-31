import random

import pytest

from crossloop.bench import LEXICON
from crossloop.domain import SIZE, WORDS, Placement
from crossloop.grid import Board, crossing_share, number, random_layout, rows


@pytest.fixture
def board():
    return Board().with_word(Placement("WICKET", 2, 0, "across"))


@pytest.mark.parametrize(
    "placement, expected",
    [
        (Placement("CINEMA", 2, 2, "down"), 1),
        (Placement("CINEMA", 3, 2, "down"), None),  # starts right under a filled square
        (Placement("ACTOR", 3, 0, "across"), None),  # parallel and touching
        (Placement("KEEPER", 2, 3, "across"), None),  # overlaps a word in its own direction
        (Placement("TROPHY", 2, 5, "down"), 1),
        (Placement("TOURNAMENT", 2, 5, "down"), None),  # runs off the grid
        (Placement("GOAL", 8, 0, "across"), 0),
    ],
)
def test_crossings(board, placement, expected):
    assert board.crossings(placement) == expected


def _runs(grid):
    lines = [*grid, *("".join(c) for c in zip(*grid, strict=True))]
    return sorted(w for line in lines for w in line.split("#") if len(w) > 1)


def test_layouts_have_eight_connected_words_and_no_stray_runs():
    rng, made = random.Random(3), 0
    for _ in range(200):
        layout = random_layout(LEXICON[:24], rng)
        if layout is None:
            continue
        made += 1
        assert len({p.answer for p in layout}) == WORDS
        grid = rows(layout)
        assert len(grid) == SIZE and _runs(grid) == sorted(p.answer for p in layout)
        assert all(crossing_share(p, layout) > 0 for p in layout)
    assert made > 20


def test_numbering_shares_a_number_when_words_share_a_start():
    layout = [
        Placement("CAT", 0, 0, "across"),
        Placement("COT", 0, 0, "down"),
        Placement("TEN", 0, 2, "down"),
    ]
    assert list(number(layout)) == ["1A", "1D", "2D"]
