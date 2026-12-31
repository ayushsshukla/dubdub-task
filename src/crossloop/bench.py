"""Tests the learner without any LLM, against simulated readers.

The simulated readers follow hidden weights that the creator never sees. This shows
that the learning algorithm works. It says nothing about real people or the LLM player.
"""

from __future__ import annotations

import random

import numpy as np

from .difficulty import DifficultyModel, sigmoid, word_features
from .domain import PERSONAS, STYLES, TARGET, TOPICS, Article, Candidate, Play, Puzzle
from .game import Game
from .learner import observations
from .planner import plan

LEXICON = """ALBUM ACTOR AWARD BUDGET BOWLER BALLOT CAPTAIN CENTURY CINEMA COACH COURT CONCERT
DEBUT DEFENCE DERBY DIRECTOR DRAMA ELECTION EXPORT FINAL FESTIVAL FUNDING GOAL GUITAR INNINGS
INFLATION JURY KEEPER LEAGUE LAUNCH LYRICS MARKET MEDAL MERGER MINISTER MUSICAL OPENER OSCAR
PARADE PENALTY PLAYLIST POLICY PREMIERE PROFIT RECORD REFEREE REMAKE RETIRE ROCKET SATELLITE
SEQUEL SERIES SINGER SPINNER STADIUM STREAM STRIKE STUDIO SUMMIT TARIFF TENNIS THEATRE TITLE
TOUR TRAILER TREATY TROPHY UMPIRE VERDICT VILLAIN VOTER WICKET WORKER""".split()


def news_day(rng: random.Random, size: int = 24) -> list[Candidate]:
    candidates = []
    for i, answer in enumerate(rng.sample(LEXICON, size)):
        topic = TOPICS[i % 3]
        article = Article(f"{topic}-{i // 6}", topic, "", "", "", "")
        clues = {s: "" for s in STYLES}
        candidates.append(Candidate(answer, article, rng.random() < 0.5, clues))
    return candidates


def hidden_reader(rng: np.random.Generator) -> np.ndarray:
    """base, own topic, headline, tricky, crossings, length: right signs, unknown sizes."""
    return rng.normal([-1.5, 2.0, 2.0, -1.0, 0.4, 0.0], [0.4, 0.5, 0.5, 0.4, 0.2, 0.2])


def simulate(puzzle: Puzzle, truth: np.ndarray, rng: np.random.Generator) -> list[Play]:
    plays = []
    for persona in PERSONAS:
        game = Game(puzzle, persona)
        chance = {w.id: sigmoid(np.dot(truth, word_features(persona, w))) for w in puzzle.words}
        answers = {w.id: w.candidate.answer for w in puzzle.words}
        for word in sorted(chance, key=chance.get, reverse=True):
            if game.over:
                break
            game.attempt(word, answers[word] if rng.random() < chance[word] else "")
        plays.append(game.result())
    return plays


def _hits(plays: list[Play]) -> int:
    return sum(TARGET[0] <= p.solved <= TARGET[1] for p in plays)


def _one_seed(args: tuple[int, int, int, int]) -> tuple[dict[str, float], list[float]]:
    seed, rounds, tests, layouts = args
    py, np_rng = random.Random(seed), np.random.default_rng(seed)
    truth = hidden_reader(np_rng)
    blank = model = DifficultyModel.blank()
    errors = []
    for n in range(rounds):
        puzzle = plan(f"{n}", "", news_day(py), model.sample(np_rng), model.mean, py, layouts)
        plays = simulate(puzzle, truth, np_rng)
        errors.append(float(np.mean([abs(p.solved - puzzle.predicted[p.persona]) for p in plays])))
        model = model.update(*observations(puzzle, plays))
    creators = {"frozen": blank.mean, "learned": model.mean, "oracle": truth}
    hits = dict.fromkeys(creators, 0)
    for _ in range(tests):
        day = news_day(py)
        for name, weights in creators.items():
            puzzle = plan("test", "", day, weights, weights, py, layouts)
            hits[name] += _hits(simulate(puzzle, truth, np_rng))
    return {k: v / (tests * len(PERSONAS)) for k, v in hits.items()}, errors


def run(seeds: int = 100, rounds: int = 5, tests: int = 3, layouts: int = 15) -> dict:
    """Hit rate on unseen days for three creators.

    frozen: never learns. learned: after `rounds` rounds. oracle: knows the hidden
    weights, so it marks the ceiling that luck in the readers allows.
    """
    from concurrent.futures import ProcessPoolExecutor  # not available in the browser

    with ProcessPoolExecutor() as pool:
        results = list(pool.map(_one_seed, [(s, rounds, tests, layouts) for s in range(seeds)]))
    rate = {k: np.array([hits[k] for hits, _ in results]) for k in results[0][0]}
    gain = rate["learned"] - rate["frozen"]
    return {
        "seeds": seeds,
        **{f"{k}_hit_rate": round(float(v.mean()), 3) for k, v in rate.items()},
        "gain": round(float(gain.mean()), 3),
        "gain_95ci": round(float(1.96 * gain.std(ddof=1) / np.sqrt(seeds)), 3),
        "prediction_error_by_round": np.mean([e for _, e in results], axis=0).round(2).tolist(),
    }
