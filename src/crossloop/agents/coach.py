"""Coach: reads how a puzzle was played and rewrites the writer's lessons."""

from __future__ import annotations

import json

from ..bus import Skill
from ..llm import LLM, Reply

MODEL = "openai/gpt-oss-120b"
MAX_LESSONS = 5
SYSTEM = f"""You coach the clue writer of a news crossword. Three readers played its latest
puzzle. The goal is for each to solve 5 or 6 of 8 words.

Work out from the guesses why words were missed or were too easy. A wrong but sensible guess
means the clue was ambiguous. A blank means the reader lacked the fact or a way in. Which words
to use is decided elsewhere, so only consider how clues are worded.

Return:
- summary: what happened and why, in at most 40 words.
- lessons: the full new list, at most {MAX_LESSONS}, each under 20 words. Keep old lessons that
  still hold, change ones this round contradicts. Make them general: never mention an answer,
  a person or a story from this puzzle."""


class Advice(Reply):
    summary: str
    lessons: list[str]


class Coach:
    def __init__(self, llm: LLM) -> None:
        self._llm = llm

    def skills(self) -> list[Skill]:
        return [Skill("coach", "review_plays", "Learns from how a puzzle played", self.review)]

    def review(self, data: dict) -> dict:
        advice = self._llm.ask(MODEL, SYSTEM, json.dumps(data, ensure_ascii=False), Advice, 1500)
        return {"summary": advice.summary, "lessons": advice.lessons[:MAX_LESSONS]}
