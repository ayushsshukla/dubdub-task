"""What the creator believes makes a word solvable.

A Bayesian logistic regression with six weights. It starts knowing nothing and is
updated only from how the player played. Six weights is deliberate: five rounds
give at most 120 word results, which cannot support anything bigger.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .domain import Persona, PuzzleWord, Style

FEATURES = ("base", "own_topic", "in_headline", "tricky_clue", "crossings", "length")
PRIOR_SD = 1.5


def features(
    persona: Persona, topic: str, in_headline: bool, style: Style, crossing: float, length: int
) -> list[float]:
    return [
        1.0,
        float(topic == persona.topic),
        float(in_headline),
        float(style == "tricky"),
        (crossing - 0.3) / 0.2,
        (length - 6) / 2,
    ]


def word_features(persona: Persona, word: PuzzleWord) -> list[float]:
    c = word.candidate
    return features(
        persona, c.article.topic, c.in_headline, word.style, word.crossing, len(c.answer)
    )


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


@dataclass(frozen=True)
class DifficultyModel:
    mean: np.ndarray
    cov: np.ndarray

    @classmethod
    def blank(cls) -> DifficultyModel:
        n = len(FEATURES)
        return cls(np.zeros(n), np.eye(n) * PRIOR_SD**2)

    def update(self, x: np.ndarray, y: np.ndarray) -> DifficultyModel:
        """Laplace approximation to the posterior, with the current belief as prior."""
        if not len(y):
            return self
        precision = np.linalg.inv(self.cov)

        def loss(w: np.ndarray) -> float:
            z = x @ w
            d = w - self.mean
            return float(np.sum(np.logaddexp(0, z) - y * z) + 0.5 * d @ precision @ d)

        w = self.mean.copy()
        hessian = precision
        for _ in range(100):
            p = sigmoid(x @ w)
            gradient = x.T @ (p - y) + precision @ (w - self.mean)
            hessian = (x.T * (p * (1 - p))) @ x + precision
            step = np.linalg.solve(hessian, gradient)
            size = 1.0
            while loss(w - size * step) > loss(w) and size > 1e-6:
                size /= 2
            w = w - size * step
            if np.abs(size * step).max() < 1e-8:
                break
        cov = np.linalg.inv(hessian)
        return DifficultyModel(w, (cov + cov.T) / 2)

    def sample(self, rng: np.random.Generator) -> np.ndarray:
        """Thompson sampling: act on one plausible belief, so unsure options get tried."""
        return rng.multivariate_normal(self.mean, self.cov)

    def to_dict(self) -> dict:
        return {"mean": self.mean.tolist(), "cov": self.cov.tolist()}

    @classmethod
    def from_dict(cls, d: dict) -> DifficultyModel:
        return cls(np.array(d["mean"]), np.array(d["cov"]))

    def describe(self) -> dict[str, str]:
        sd = np.sqrt(np.diag(self.cov))
        return {f: f"{m:+.2f} ± {s:.2f}" for f, m, s in zip(FEATURES, self.mean, sd, strict=True)}
