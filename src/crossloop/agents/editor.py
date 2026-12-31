"""Editor: checks clues against the facts. A different model from the writer, on purpose."""

from __future__ import annotations

import json
from typing import Literal

from ..bus import Skill
from ..llm import LLM, Reply

MODEL = "qwen/qwen3.8-27b"
SYSTEM = """You edit clues for a news crossword. Compare each clue with the facts it came from.
Report a clue only if it has a real fault:

- it says something the facts do not support
- it fits several answers equally well
- the answer does not match the clue, such as a first name clued as if it were a surname
- it gives the answer away by using it or a word with the same root
- it jokes about someone's suffering

Do not report clues just for being hard, easy or plain. If all are fine, return an empty list.
Keep each problem under 15 words."""


class Problem(Reply):
    answer: str
    style: Literal["direct", "tricky"]
    problem: str


class Review(Reply):
    problems: list[Problem]


class Editor:
    def __init__(self, llm: LLM) -> None:
        self._llm = llm

    def skills(self) -> list[Skill]:
        return [Skill("editor", "review_clues", "Checks clues against the facts", self.review)]

    def review(self, data: dict) -> dict:
        return self._llm.ask(
            MODEL, SYSTEM, json.dumps(data, ensure_ascii=False), Review, 2000
        ).model_dump()
