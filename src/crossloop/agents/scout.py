"""Scout: finds words in the day's stories that would make good answers."""

from __future__ import annotations

import json

from ..bus import Skill
from ..llm import LLM, Reply

MODEL = "openai/gpt-oss-120b"
SYSTEM = """You pick answers for a news crossword played by ordinary readers in India.
From the stories given, choose about 9 single words that would be satisfying answers.

- Copy each word exactly as it appears in that story's title or text.
- 3 to 9 letters, A-Z only. No spaces, hyphens, digits or abbreviations.
- At least half must be ordinary words a reader would enjoy guessing, such as WICKET, BUDGET,
  SEQUEL or TRAILER.
- Use a name only if most Indian newspaper readers would know it. For a person, use the name
  they are famous by, never the first name of someone known by their surname.
- Every word must matter to its story.
- Take about half from titles and half that appear only in the text.
- Spread them across all the stories. Skip dull words such as "said", "today" or "year".
- Skip stories about deaths, violence, divorce or other private pain. This is a game."""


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
