"""Scout: finds words in the day's stories that would make good answers."""

from __future__ import annotations

import json

from ..bus import Skill
from ..llm import LLM, Reply

MODEL = "openai/gpt-oss-120b"
SYSTEM = """You pick answers for a news crossword played by ordinary readers in India.
From the stories given, choose about 12 single words that would be satisfying answers.

- Copy each word exactly as it appears in that story's title or text.
- 3 to 9 letters, A-Z only. No spaces, hyphens, digits or abbreviations.
- Choose words central to the story: people's surnames, places, teams, films, key nouns.
- Take about half from titles and half that appear only in the text.
- Spread them across all the stories. Skip dull words such as "said", "today" or "year".
- Skip words tied to deaths, assault or other tragedies. This is a game."""


class Pick(Reply):
    story: str
    word: str


class Picks(Reply):
    picks: list[Pick]


class Scout:
    def __init__(self, llm: LLM) -> None:
        self._llm = llm

    def skills(self) -> list[Skill]:
        return [Skill("scout", "find_words", "Finds crossword answers in stories", self.find)]

    def find(self, data: dict) -> dict:
        return self._llm.ask(
            MODEL, SYSTEM, json.dumps(data, ensure_ascii=False), Picks, 1800
        ).model_dump()
