"""Writer: turns answers into clues, and revises the ones the editor sends back."""

from __future__ import annotations

import json

from ..bus import Skill
from ..llm import LLM, Reply

MODEL = "openai/gpt-oss-120b"
SYSTEM = """You write clues for a news crossword. For every answer, write two clues based on
the facts given:

- direct: states the news plainly, so someone who saw the story gets it at once.
- tricky: same fact, but with wordplay, a sideways angle or a light joke. Still fair.

Rules for both: at most 14 words. True to the facts. Points to one answer only. Never use the
answer, part of it, or a word with the same root. Never mention "the article" or "the news".

`lessons` holds what past players taught you. Follow them.
If an answer comes with `problems`, an editor rejected your last clues: fix exactly that."""


class CluePair(Reply):
    answer: str
    direct: str
    tricky: str


class Clues(Reply):
    clues: list[CluePair]


class Writer:
    def __init__(self, llm: LLM) -> None:
        self._llm = llm

    def skills(self) -> list[Skill]:
        return [Skill("writer", "write_clues", "Writes and revises clues", self.write)]

    def write(self, data: dict) -> dict:
        return self._llm.ask(
            MODEL, SYSTEM, json.dumps(data, ensure_ascii=False), Clues, 3500
        ).model_dump()
