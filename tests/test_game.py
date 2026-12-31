import pytest

from crossloop.domain import PERSONAS, Article, Candidate, Placement, Puzzle, PuzzleWord
from crossloop.game import Game
from crossloop.table import fits

SPORTS = PERSONAS[0]
LAYOUT = [
    ("1D", "TRAILER", 0, 0, "down"),
    ("2D", "WICKET", 0, 6, "down"),
    ("3A", "ALBUM", 2, 0, "across"),
    ("4D", "BUDGET", 2, 2, "down"),
    ("5D", "MEDAL", 2, 4, "down"),
    ("6D", "MERGER", 3, 8, "down"),
    ("7A", "ACTOR", 5, 4, "across"),
    ("8A", "SINGER", 8, 3, "across"),
]


@pytest.fixture
def game():
    article = Article("S1", "sports", "", "", "", "")
    words = tuple(
        PuzzleWord(
            id, Placement(a, r, c, d), Candidate(a, article, True, {"direct": "?"}), "direct", 0.2
        )
        for id, a, r, c, d in LAYOUT
    )
    return Game(Puzzle("p", "", words, {}), SPORTS)


def test_right_answers_fill_crossing_letters(game):
    assert game.attempt("1D", "Trailer").correct
    assert next(v for v in game.view() if v["word"] == "3A")["letters"] == "A____"


def test_gives_up_after_the_personas_limit_of_misses_in_a_row(game):
    for word, guess in (("1D", ""), ("2D", "BATTER"), ("3A", "ALBUM"), ("4D", ""), ("5D", "")):
        game.attempt(word, guess)
    assert not game.over  # the right answer reset the count
    game.attempt("6D", "")
    assert game.gave_up and game.over
    assert game.result().solved == 1
    with pytest.raises(ValueError):
        game.attempt("7A", "ACTOR")


@pytest.mark.parametrize(
    "guess, pattern, expected",
    [
        ("wicket", "______", "WICKET"),
        ("WICKETS", "______", ""),
        ("MEDAL", "_O___", ""),
        ("new era", "N_____", "NEWERA"),
        ("", "___", ""),
    ],
)
def test_fits(guess, pattern, expected):
    assert fits(guess, pattern) == expected
