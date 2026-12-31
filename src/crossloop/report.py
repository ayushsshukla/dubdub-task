"""Writes what the brief asks for: puzzle files and the improvement log."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .creator import Mind
from .domain import PERSONAS, TARGET, Play, Puzzle
from .grid import rows


def puzzle_json(puzzle: Puzzle, plays: list[Play]) -> dict:
    return {
        "puzzle_id": puzzle.id,
        "news_date": puzzle.date,
        "grid": rows([w.placement for w in puzzle.words]),
        "words": [
            {
                "id": w.id,
                "direction": w.placement.direction,
                "row": w.placement.row + 1,
                "col": w.placement.col + 1,
                "answer": w.candidate.answer,
                "clue": w.clue,
                "topic": w.candidate.article.topic,
                "source": {
                    "title": w.candidate.article.title,
                    "url": w.candidate.article.url,
                    "published_date": w.candidate.article.date,
                },
            }
            for w in puzzle.words
        ],
        "plays": [
            {
                "persona": p.persona,
                "attempts": [{"word": a.word, "guess": a.guess} for a in p.attempts],
                "gave_up": p.gave_up,
                "words_solved": p.solved,
            }
            for p in plays
        ],
    }


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def summary(puzzle: Puzzle, plays: list[Play], no_news: int) -> dict:
    solved = {p.persona: p.solved for p in plays}
    return {
        "puzzle": puzzle.id,
        "news_date": puzzle.date,
        "solved": solved,
        "gave_up": [p.persona for p in plays if p.gave_up],
        "in_target": sum(TARGET[0] <= n <= TARGET[1] for n in solved.values()),
        "predicted": puzzle.predicted,
        "prediction_error": round(
            float(np.mean([abs(solved[k] - v) for k, v in puzzle.predicted.items()])), 2
        ),
        "mix": {
            "in_headline": sum(w.candidate.in_headline for w in puzzle.words),
            "tricky": sum(w.style == "tricky" for w in puzzle.words),
        },
        "solved_without_news": no_news,
    }


def change(before: Mind, after: Mind, coach: str) -> dict:
    return {
        "difficulty_before": before.model.describe(),
        "difficulty_after": after.model.describe(),
        "coach": coach,
        "lessons_added": [x for x in after.lessons if x not in before.lessons],
        "lessons_dropped": [x for x in before.lessons if x not in after.lessons],
    }


def _table(entries: list[dict]) -> list[str]:
    names = [u.name for u in PERSONAS]
    lines = [
        "| Puzzle | News | " + " | ".join(names) + " | In target | Prediction error "
        "| Headline words | Tricky clues | Solved with no news |",
        "|---" * (len(names) + 7) + "|",
    ]
    for e in entries:
        solved = " | ".join(f"{e['solved'][n]} (expected {e['predicted'][n]:.1f})" for n in names)
        lines.append(
            f"| {e['puzzle']} | {e['news_date']} | {solved} | {e['in_target']}/3 "
            f"| {e['prediction_error']:.2f} | {e['mix']['in_headline']}/8 | {e['mix']['tricky']}/8 "
            f"| {e['solved_without_news']}/8 |"
        )
    return lines


def improvement_log(entries: list[dict]) -> str:
    lines = [
        "# Improvement log",
        "",
        "Written by the code after each round. Target: every persona solves 5 or 6 of 8.",
        "",
        *_table(entries),
    ]
    for n, e in enumerate(entries, 1):
        c = e["change"]
        lines += ["", f"## Round {n}: {e['news_date']}", "", f"**Coach:** {c['coach']}", ""]
        lines += ["| Belief | Before | After |", "|---|---|---|"]
        after = c["difficulty_after"]
        lines += [f"| {k} | {v} | {after[k]} |" for k, v in c["difficulty_before"].items()]
        for word in ("added", "dropped"):
            if lessons := c[f"lessons_{word}"]:
                lines += ["", f"**Lessons {word}**", "", *(f"- {x}" for x in lessons)]
    return "\n".join(lines) + "\n"


def comparison(learned: list[dict], frozen: list[dict]) -> str:
    def total(entries: list[dict]) -> str:
        return f"{sum(e['in_target'] for e in entries)} of {3 * len(entries)}"

    return (
        "\n".join(
            [
                "# Did it really improve?",
                "",
                "Same unseen days, same player. The frozen creator never learned anything.",
                f"Personas in target: **learned {total(learned)}, frozen {total(frozen)}**.",
                "",
                "## Learned",
                "",
                *_table(learned),
                "",
                "## Frozen",
                "",
                *_table(frozen),
            ]
        )
        + "\n"
    )
