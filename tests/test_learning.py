import itertools
import random
from dataclasses import replace

import numpy as np
import pytest

from crossloop.bench import news_day, run
from crossloop.difficulty import FEATURES, DifficultyModel, sigmoid
from crossloop.planner import plan, solved_distribution


def brute_force(p, patience):
    """Play out every hit/miss sequence, easiest word first."""
    p = sorted(p, reverse=True)
    dist = np.zeros(len(p) + 1)
    for results in itertools.product((0, 1), repeat=len(p)):
        chance = np.prod([q if hit else 1 - q for q, hit in zip(p, results, strict=True)])
        solved = streak = 0
        for hit in results:
            if streak == patience:
                break
            solved, streak = (solved + 1, 0) if hit else (solved, streak + 1)
        dist[solved] += chance
    return dist


@pytest.mark.parametrize("patience", [3, 4, 6])
def test_solved_distribution_matches_brute_force(patience):
    p = np.random.default_rng(patience).random((4, 8))
    fast = solved_distribution(p, patience)
    for row, expected in zip(fast, p, strict=True):
        assert row == pytest.approx(brute_force(expected, patience))


def test_update_recovers_the_signs_of_hidden_weights():
    rng = np.random.default_rng(0)
    truth = np.array([-1.0, 2.0, 1.5, -1.5, 0.5, 0.0])
    x = np.column_stack([np.ones(600), rng.integers(0, 2, (600, 3)), rng.normal(size=(600, 2))])
    y = (rng.random(600) < sigmoid(x @ truth)).astype(float)
    model = DifficultyModel.blank().update(x, y)
    assert model.mean == pytest.approx(truth, abs=0.5)
    assert np.all(np.diag(model.cov) < np.diag(DifficultyModel.blank().cov))
    assert len(model.mean) == len(FEATURES)


def test_two_small_updates_agree_with_one_big_one():
    rng = np.random.default_rng(1)
    x, y = rng.normal(size=(40, 6)), rng.integers(0, 2, 40).astype(float)
    once = DifficultyModel.blank().update(x, y)
    twice = DifficultyModel.blank().update(x[:20], y[:20]).update(x[20:], y[20:])
    assert twice.mean == pytest.approx(once.mean, abs=0.35)


def test_bench_reports_all_three_creators():
    result = run(seeds=2, rounds=1, tests=1, layouts=2)
    assert {"frozen_hit_rate", "learned_hit_rate", "oracle_hit_rate"} <= result.keys()


def test_no_clue_names_another_answer_in_the_grid():
    day = news_day(random.Random(5))
    everything = " ".join(c.answer for c in day)
    spoiled = [replace(c, clues={"direct": f"Not {everything}", "tricky": "Fine"}) for c in day]
    blank = DifficultyModel.blank().mean
    puzzle = plan("p", "", spoiled, blank, blank, random.Random(1), 3)
    assert {w.style for w in puzzle.words} == {"tricky"}
